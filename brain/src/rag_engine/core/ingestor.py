# src/rag_engine/core/ingestor.py
"""
Módulo simplificado para ingestión RAG.
Consolida: vectorización (Gemini) + indexación (pgvector).
Se ejecuta una sola vez para cargar documentos a la base vectorizada.
"""
from abc import ABC, abstractmethod
from typing import List
from sqlmodel import Session
import google.generativeai as genai
import os

from src.database.session import engine


class Ingestor(ABC):
    """
    Clase base para ingestión de documentos a la base vectorizada.
    Template Method: cargar → separar → vectorizar → indexar.
    """
    
    def __init__(self, categoria: str, fuente: str):
        self.categoria = categoria
        self.fuente = fuente
        # Configurar Gemini para embeddings
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
    
    @abstractmethod
    def cargar(self) -> str:
        """Lee el archivo y devuelve el contenido crudo."""
        pass
    
    @abstractmethod
    def separar(self, contenido: str) -> List[str]:
        """Divide el contenido en fragmentos lógicos."""
        pass
    
    async def generar_embedding(self, texto: str) -> List[float]:
        """Genera embedding (Gemini o Mock aleatorio)."""
        import random
        # Si no hay key o estamos en modo mock explícito
        if not os.getenv("GEMINI_API_KEY") or os.getenv("MOCK_RAG") == "true":
            print("   🎲 Usando embeddings aleatorios (Mock Mode)")
            return [random.random() for _ in range(768)]

        result = genai.embed_content(
            model="models/text-embedding-004",
            content=texto,
            task_type="retrieval_document",
            title="Documento RAG"
        )
        return result['embedding']
    
    def indexar_fragmento(self, texto: str, vector: List[float]):
        """Guarda fragmento + vector en pgvector."""
        from src.database.models import BaseConocimiento
        
        with Session(engine) as session:
            fragmento = BaseConocimiento(
                contenido_textual=texto,
                vector_embedding=vector,
                fuente_cita=self.fuente,
                categoria=self.categoria
            )
            session.add(fragmento)
            session.commit()
    
    async def procesar(self):
        """
        TEMPLATE METHOD: Cargar → Separar → Vectorizar → Indexar.
        """
        print(f"📄 Procesando: {self.fuente}")
        
        contenido = self.cargar()
        if not contenido:
            print("   ⚠️ Archivo vacío o no encontrado.")
            return
        
        fragmentos = self.separar(contenido)
        print(f"   🧩 Se generaron {len(fragmentos)} fragmentos.")
        
        for i, frag in enumerate(fragmentos):
            try:
                vector = await self.generar_embedding(frag)
                self.indexar_fragmento(frag, vector)
                if len(fragmentos) < 20 or i % 5 == 0:
                    print(f"      ✅ Indexado fragmento {i+1}/{len(fragmentos)}")
            except Exception as e:
                print(f"      ❌ Error en fragmento {i+1}: {e}")
        
        print(f"✨ Procesamiento completado para {self.fuente}")
