import os, json, hashlib
from pathlib import Path
from google import genai
from google.genai import types
from pinecone import Pinecone

class KnowledgeBase:
    """Gemini embeddings + Pinecone semantic retrieval."""
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.index_name = os.getenv("PINECONE_INDEX", "supportgen-knowledge")
        try:
            self.dimension = int(os.getenv("PINECONE_DIMENSION", "768"))
        except ValueError:
            self.dimension = 768
        try:
            self.client = genai.Client(api_key=self.api_key) if self.api_key else None
        except Exception as exc:
            self.client = None
            print(f"Gemini client unavailable: {exc}")
        try:
            pinecone_key = os.getenv("PINECONE_API_KEY")
            self.pc = Pinecone(api_key=pinecone_key) if pinecone_key else None
        except Exception as exc:
            self.pc = None
            print(f"Pinecone client unavailable: {exc}")
        self.index = None
        self.connection_error = None if self.pc else "Pinecone client is not configured."
        self._connection_attempted = False

    def _ensure_index(self):
        # Do not make network calls while Vercel imports the Flask app. A slow
        # Pinecone response during a cold start can make every route return 500.
        if self.index:
            return True
        if self._connection_attempted:
            return False
        self._connection_attempted = True
        if not self.pc:
            return False
        try:
            self._connect_index()
            self.connection_error = None
            return True
        except Exception as exc:
            self.connection_error = str(exc)
            print(f"Pinecone unavailable: {exc}")
            return False

    def _connect_index(self):
        # Reuse an existing project index. Creating one on every misconfigured
        # name can exhaust Pinecone's serverless-index quota (commonly 5).
        indexes = list(self.pc.list_indexes())
        names = [item["name"] for item in indexes]
        if self.index_name not in names:
            compatible = []
            for item in indexes:
                details = self.pc.describe_index(item["name"])
                dimension = details.get("dimension") if isinstance(details, dict) else getattr(details, "dimension", None)
                if dimension == self.dimension:
                    compatible.append(item["name"])

            if not compatible:
                available = ", ".join(names) if names else "(none)"
                raise RuntimeError(
                    f"Pinecone index '{self.index_name}' was not found, and no existing "
                    f"index has the required {self.dimension} dimensions. Available indexes: {available}. "
                    "Set PINECONE_INDEX in .env to an existing compatible index."
                )

            self.index_name = compatible[0]
            print(f"PINECONE_INDEX was not found; reusing existing index '{self.index_name}'.")
        self.index = self.pc.Index(self.index_name)

    def embed(self, text):
        if not self.client:
            raise RuntimeError("GEMINI_API_KEY is missing.")
        result = self.client.models.embed_content(
            model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
            contents=text,
            config=types.EmbedContentConfig(output_dimensionality=self.dimension)
        )
        return result.embeddings[0].values

    def seed_from_json(self, path):
        if not self._ensure_index():
            raise RuntimeError("Pinecone is not connected. Add PINECONE_API_KEY to .env.")
        path = Path(path)
        if not path.is_absolute():
            path = Path(__file__).resolve().parent.parent / path
        with open(path, encoding="utf-8") as file:
            items = json.load(file)
        vectors = []
        for item in items:
            text = f"Question: {item['question']}\nAnswer: {item['answer']}\nCategory: {item.get('category','General')}"
            vector_id = hashlib.md5(item["question"].encode()).hexdigest()
            vectors.append({
                "id": vector_id, "values": self.embed(text),
                "metadata": {"text": text, "question": item["question"],
                             "category": item.get("category", "General")}
            })
        for start in range(0, len(vectors), 50):
            self.index.upsert(vectors=vectors[start:start+50])
        return len(vectors)

    def search(self, query, top_k=4):
        if not self._ensure_index():
            return []
        vector = self.embed(query)
        response = self.index.query(vector=vector, top_k=top_k, include_metadata=True)
        matches = []
        for match in response.matches:
            if match.score >= float(os.getenv("RETRIEVAL_THRESHOLD", "0.35")):
                metadata = match.metadata or {}
                matches.append({"question": metadata.get("question", ""),
                                "text": metadata.get("text", ""),
                                "category": metadata.get("category", "General"),
                                "score": round(float(match.score), 3)})
        return matches
