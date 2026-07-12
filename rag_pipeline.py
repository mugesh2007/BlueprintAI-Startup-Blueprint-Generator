"""
rag_pipeline.py — LangChain + FAISS RAG pipeline
"""
import os
import logging
from pathlib import Path
from typing import Optional

from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings

from agent_config import AGENT_INSTRUCTIONS

logger = logging.getLogger(__name__)

RAG_DOCS_DIR   = Path(__file__).parent / "rag_docs"
FAISS_INDEX    = Path(__file__).parent / "faiss_index"

_cfg           = AGENT_INSTRUCTIONS["rag"]
CHUNK_SIZE     = _cfg["chunk_size"]
CHUNK_OVERLAP  = _cfg["chunk_overlap"]
EMBED_MODEL    = _cfg["embedding_model"]
TOP_K          = _cfg["top_k_documents"]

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
        self._embeddings: Optional[HuggingFaceEmbeddings] = None
        self._vectorstore: Optional[FAISS] = None
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
        )
        self._ready = False

    def initialize(self):
        try:
            self._embeddings = HuggingFaceEmbeddings(
                model_name=EMBED_MODEL,
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True},
            )
            if FAISS_INDEX.exists():
                logger.info("Loading FAISS index …")
                self._vectorstore = FAISS.load_local(
                    str(FAISS_INDEX), self._embeddings,
                    allow_dangerous_deserialization=True,
                )
            else:
                logger.info("Building FAISS index from seed knowledge …")
                chunks = self._splitter.create_documents([SEED_KNOWLEDGE])
                self._vectorstore = FAISS.from_documents(chunks, self._embeddings)
                self._save()
                self._ingest_dir(RAG_DOCS_DIR)
            self._ready = True
            logger.info("RAG pipeline ready.")
        except Exception as e:
            logger.error("RAG init failed: %s", e)

    def ingest_file(self, path: str) -> int:
        if not self._ready:
            self.initialize()
        try:
            docs   = self._load(path)
            chunks = self._splitter.split_documents(docs)
            if not chunks:
                return 0
            if self._vectorstore is None:
                self._vectorstore = FAISS.from_documents(chunks, self._embeddings)
            else:
                self._vectorstore.add_documents(chunks)
            self._save()
            return len(chunks)
        except Exception as e:
            logger.error("Ingest error %s: %s", path, e)
            return 0

    def retrieve(self, query: str, k: int = TOP_K) -> str:
        if not self._ready or self._vectorstore is None:
            return ""
        try:
            results = self._vectorstore.similarity_search(query, k=k)
            return "\n\n".join(d.page_content for d in results)
        except Exception as e:
            logger.error("Retrieval error: %s", e)
            return ""

    # ── helpers ──────────────────────────────────────────────────────────────
    def _ingest_dir(self, d: Path):
        if not d.exists():
            return
        for f in d.iterdir():
            if f.suffix.lower() in (".pdf", ".txt"):
                self.ingest_file(str(f))

    @staticmethod
    def _load(path: str) -> list:
        ext = Path(path).suffix.lower()
        if ext == ".pdf":
            return PyPDFLoader(path).load()
        if ext == ".txt":
            return TextLoader(path, encoding="utf-8").load()
        return []

    def _save(self):
        if self._vectorstore:
            FAISS_INDEX.mkdir(parents=True, exist_ok=True)
            self._vectorstore.save_local(str(FAISS_INDEX))


rag = RAGPipeline()
