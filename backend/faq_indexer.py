import os
import json
import numpy as np
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

class FAQIndexer:
    def __init__(self):
        self.excel_path = os.path.join(os.path.dirname(__file__), "data", "faqs.xlsx")
        self.index_path = os.path.join(os.path.dirname(__file__), "data", "faq_index.json")
        self.faqs = []
        self.embeddings = []
        self.index_status = "Not Indexed"
        self.index_type = "None"
        
        self.load_data()
        
    def load_data(self):
        # Trigger mock generator if Excel does not exist
        if not os.path.exists(self.excel_path):
            print("FAQ Excel file not found. Generating mock FAQs...")
            try:
                from mock_generator import generate_faq_excel
                generate_faq_excel()
            except Exception as e:
                print(f"Failed to generate mock FAQs: {e}")
                
        if os.path.exists(self.excel_path):
            try:
                df = pd.read_excel(self.excel_path)
                self.faqs = df.to_dict('records')
                print(f"Loaded {len(self.faqs)} Q&A pairs from Excel.")
            except Exception as e:
                print(f"Error reading FAQ Excel file: {e}")
                self.faqs = []
                
        # Try loading saved embeddings index
        if os.path.exists(self.index_path):
            try:
                with open(self.index_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.faqs = data.get("faqs", [])
                    self.embeddings = [np.array(emb) for emb in data.get("embeddings", [])]
                    self.index_type = data.get("index_type", "Gemini Embeddings")
                    self.index_status = f"Loaded vector index with {len(self.faqs)} FAQ records."
                    print("Loaded existing FAQ vector index.")
            except Exception as e:
                print(f"Error loading FAQ vector index: {e}")
                self.index_status = "Failed to load index, using Excel direct fallback"

    def build_index(self, api_key: str = None):
        """
        Builds the FAQ vector index using Gemini Embeddings if API key is provided,
        or falls back to a custom word-overlap index.
        """
        if not self.faqs:
            print("No FAQs available to index.")
            return False
            
        api_key = api_key or os.getenv("GEMINI_API_KEY")
        
        if api_key:
            try:
                print("Connecting to Gemini API to generate embeddings...")
                from google import genai
                client = genai.Client(api_key=api_key)
                
                new_embeddings = []
                for i, faq in enumerate(self.faqs):
                    print(f"Embedding question {i+1}/{len(self.faqs)}: '{faq['Question']}'")
                    response = client.models.embed_content(
                        model='text-embedding-004',
                        contents=faq['Question']
                    )
                    # Extract embedding vector
                    emb = response.embeddings[0].values
                    new_embeddings.append(emb)
                
                self.embeddings = [np.array(emb) for emb in new_embeddings]
                self.index_type = "Gemini Semantic Embeddings (text-embedding-004)"
                self.index_status = f"Indexed {len(self.faqs)} FAQs successfully with Gemini Embeddings."
                
                # Save index to file (convert numpy arrays to lists for JSON serialization)
                save_data = {
                    "faqs": self.faqs,
                    "embeddings": [emb.tolist() for emb in self.embeddings],
                    "index_type": self.index_type
                }
                
                os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
                with open(self.index_path, 'w', encoding='utf-8') as f:
                    json.dump(save_data, f, ensure_ascii=False, indent=2)
                
                print("Gemini FAQ index successfully built and saved locally.")
                return True
                
            except Exception as e:
                print(f"Error generating Gemini embeddings: {e}. Falling back to Keyword Indexing.")
        
        # Keyword-overlap index fallback
        self.index_type = "Keyword Similarity Index (Offline Fallback)"
        self.index_status = f"Indexed {len(self.faqs)} FAQs using word-token overlap matcher."
        self.embeddings = []
        print("Offline keyword FAQ index initialized.")
        return True

    def cosine_similarity(self, a, b):
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return np.dot(a, b) / (norm_a * norm_b)

    def keyword_similarity(self, query: str, doc: str):
        """
        Calculates token-overlap similarity between query and doc as an offline fallback.
        """
        def get_words(text):
            return set(re.findall(r'\w+', text.lower()))
            
        import re
        q_words = get_words(query)
        d_words = get_words(doc)
        
        if not q_words:
            return 0.0
            
        intersection = q_words.intersection(d_words)
        union = q_words.union(d_words)
        
        # Jaccard index + basic term overlap boosting
        return len(intersection) / len(union) if union else 0.0

    def search(self, query: str, api_key: str = None, top_k: int = 2):
        """
        Searches FAQs using vector similarity (if index is loaded) or keyword matching fallback.
        """
        if not self.faqs:
            return []
            
        api_key = api_key or os.getenv("GEMINI_API_KEY")
        
        # Try semantic search if we have embeddings and API key
        if self.embeddings and len(self.embeddings) == len(self.faqs) and api_key:
            try:
                from google import genai
                client = genai.Client(api_key=api_key)
                
                response = client.models.embed_content(
                    model='text-embedding-004',
                    contents=query
                )
                query_emb = np.array(response.embeddings[0].values)
                
                results = []
                for i, faq in enumerate(self.faqs):
                    sim = self.cosine_similarity(query_emb, self.embeddings[i])
                    results.append({
                        "question": faq["Question"],
                        "answer": faq["Answer"],
                        "similarity": float(sim),
                        "match_type": "semantic"
                    })
                
                # Sort by similarity descending
                results.sort(key=lambda x: x["similarity"], reverse=True)
                return results[:top_k]
                
            except Exception as e:
                print(f"Semantic search failed: {e}. Falling back to keyword search.")
                
        # Keyword-overlap fallback search
        results = []
        for faq in self.faqs:
            sim = self.keyword_similarity(query, faq["Question"])
            results.append({
                "question": faq["Question"],
                "answer": faq["Answer"],
                "similarity": float(sim),
                "match_type": "keyword"
            })
            
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]

    def get_status(self):
        return {
            "index_status": self.index_status,
            "index_type": self.index_type,
            "faq_count": len(self.faqs)
        }
