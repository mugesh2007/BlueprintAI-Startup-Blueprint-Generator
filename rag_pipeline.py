"""
rag_pipeline.py — Lightweight BM25 RAG pipeline (no PyTorch / no neural model)

Replaces sentence-transformers + FAISS with pure-Python BM25 (rank_bm25).
RAM at startup: ~0 MB model overhead  (vs ~400 MB for sentence-transformers).
Safe on Render's 512 MB free-tier.
"""
import pickle
import logging
from pathlib import Path
from typing import Optional

from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.retrievers import BM25Retriever

from agent_config import AGENT_INSTRUCTIONS

logger = logging.getLogger(__name__)

RAG_DOCS_DIR = Path(__file__).parent / "rag_docs"
CORPUS_CACHE = Path(__file__).parent / "faiss_index" / "bm25_corpus.pkl"

_cfg          = AGENT_INSTRUCTIONS["rag"]
CHUNK_SIZE    = _cfg["chunk_size"]
CHUNK_OVERLAP = _cfg["chunk_overlap"]
TOP_K         = _cfg["top_k_documents"]

# ---------------------------------------------------------------------------
#  Built-in seed knowledge (always available even without uploaded PDFs)
# ---------------------------------------------------------------------------
SEED_KNOWLEDGE = """
STARTUP INDIA SCHEME:
Launched January 16 2016. Offers DPIIT recognition, 3-year income-tax exemption,
self-certification under labour/environment laws, faster patent examination,
Fund of Funds (₹10,000 Cr corpus via SIDBI).

MSME / UDYAM REGISTRATION:
Register on udyamregistration.gov.in. Benefits: priority sector lending,
CGTMSE credit guarantee, ISO certification subsidy, protection against delayed payments.

PMEGP:
Margin money subsidy 15-35%. Max project cost ₹50 lakh (manufacturing), ₹20 lakh (service).
Implemented by KVIC.

MUDRA YOJANA:
Shishu: up to ₹50,000 | Kishor: ₹50,001-₹5 lakh | Tarun: ₹5-10 lakh.
Collateral-free. Interest: 8.4-12% depending on lender.

SIDBI: Provides direct/indirect finance and venture capital for MSMEs and startups.

LEGAL STRUCTURES IN INDIA:
1. Sole Proprietorship — PAN/GST only.
2. Partnership Firm — Indian Partnership Act 1932.
3. LLP — MCA portal, ₹500-₹2,000 fee.
4. Private Limited Company — SPICe+ form on MCA21, min ₹1 lakh capital.
5. OPC — single founder with Pvt Ltd benefits.

GST: Mandatory if turnover > ₹40 lakh (goods) or ₹20 lakh (services).

FUNDING STAGES:
Pre-Seed ₹5-50 lakh | Seed ₹50 lakh-₹3 Cr | Series A ₹3-30 Cr | Series B+ ₹30 Cr+.

TAM/SAM/SOM:
TAM = Total Addressable Market. SAM = Serviceable Addressable Market.
SOM = Serviceable Obtainable Market (realistic capture in 1-3 years).

KEY INCUBATORS:
IIMA-CIIE, IIT Bombay SINE, NASSCOM 10K Startups, T-Hub Hyderabad,
Kerala Startup Mission, NSRCEL IIM Bangalore, Atal Incubation Centres (AIM).

BUSINESS MODELS: SaaS, Marketplace, Freemium, Subscription, D2C,
Franchise, Commission, Licensing, Pay-per-use, Advertising, Social Enterprise.

DIGITAL MARKETING: SEO, Content Marketing, Social Media (Instagram, LinkedIn, YouTube),
Performance Marketing (Google/Meta Ads), Email, Influencer, Community Building.
"""


class RAGPipeline:
    def __init__(self):
        self._docs: list = []
        self._retriever: Optional[BM25Retriever] = None
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
        )
        self._ready = False

    # ------------------------------------------------------------------
    #  Public API
    # ------------------------------------------------------------------

    def initialize(self):
        """
        Build or reload the BM25 corpus.  No network calls, no model downloads
        — completes in under a second so gunicorn stays alive during startup.
        """
        try:
            if CORPUS_CACHE.exists():
                logger.info("Loading BM25 corpus from cache …")
                with open(CORPUS_CACHE, "rb") as f:
                    self._docs = pickle.load(f)
            else:
                logger.info("Building BM25 corpus from seed knowledge …")
                self._docs = self._splitter.create_documents([SEED_KNOWLEDGE])
                self._ingest_dir(RAG_DOCS_DIR, save=False)
                self._save_corpus()

            self._build_retriever()
            self._ready = True
            logger.info("RAG pipeline ready (%d chunks).", len(self._docs))
        except Exception as e:
            logger.error("RAG init failed: %s", e)

    def ingest_file(self, path: str) -> int:
        if not self._ready:
            self.initialize()
        try:
            raw    = self._load(path)
            chunks = self._splitter.split_documents(raw)
            if not chunks:
                return 0
            self._docs.extend(chunks)
            self._build_retriever()
            self._save_corpus()
            return len(chunks)
        except Exception as e:
            logger.error("Ingest error %s: %s", path, e)
            return 0

    def retrieve(self, query: str, k: int = TOP_K) -> str:
        if not self._ready or self._retriever is None:
            return ""
        try:
            results = self._retriever.invoke(query)
            return "\n\n".join(d.page_content for d in results[:k])
        except Exception as e:
            logger.error("Retrieval error: %s", e)
            return ""

    # ------------------------------------------------------------------
    #  Internal helpers
    # ------------------------------------------------------------------

    def _build_retriever(self):
        if self._docs:
            self._retriever = BM25Retriever.from_documents(self._docs, k=TOP_K)

    def _ingest_dir(self, d: Path, save: bool = True):
        if not d.exists():
            return
        for f in d.iterdir():
            if f.suffix.lower() in (".pdf", ".txt"):
                raw    = self._load(str(f))
                chunks = self._splitter.split_documents(raw)
                self._docs.extend(chunks)
        if save:
            self._build_retriever()
            self._save_corpus()

    @staticmethod
    def _load(path: str) -> list:
        ext = Path(path).suffix.lower()
        if ext == ".pdf":
            return PyPDFLoader(path).load()
        if ext == ".txt":
            return TextLoader(path, encoding="utf-8").load()
        return []

    def _save_corpus(self):
        CORPUS_CACHE.parent.mkdir(parents=True, exist_ok=True)
        with open(CORPUS_CACHE, "wb") as f:
            pickle.dump(self._docs, f)


rag = RAGPipeline()
