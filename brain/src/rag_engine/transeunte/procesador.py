# src/rag_engine/transeunte/procesador.py
"""
Procesador específico para cargar reglamento.txt a la base vectorizada.
Se ejecuta una sola vez para indexar el documento.
"""
import os
from typing import List
from src.rag_engine.core.ingestor import Ingestor


class ProcesadorReglamentoTranseunte(Ingestor):
    """
    Carga y vectoriza 'reglamento.txt' del directorio transeunte.
    """
    
    def __init__(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.ruta_archivo = os.path.join(base_dir, "reglamento.txt")
        
        super().__init__(
            categoria="transeunte",
            fuente="Reglamento Transeúnte 2025"
        )

    def cargar(self) -> str:
        if not os.path.exists(self.ruta_archivo):
            print(f"Error: No se encuentra {self.ruta_archivo}")
            return ""
        with open(self.ruta_archivo, "r", encoding="utf-8") as f:
            return f.read()

    def separar(self, contenido: str) -> List[str]:
        """Separa por párrafos dobles, agrupa títulos cortos con contenido."""
        bloques = contenido.split('\n\n')
        fragmentos = []
        buffer = ""
        
        for bloque in bloques:
            bloque = bloque.strip()
            if not bloque:
                continue
            
            # Si es título corto, acumularlo
            if len(bloque) < 50 and not bloque.startswith("*"):
                buffer = bloque
            else:
                fragmento = f"{buffer}\n{bloque}" if buffer else bloque
                fragmentos.append(fragmento)
                buffer = ""
        
        if buffer:
            fragmentos.append(buffer)
            
        return fragmentos


# Script de ejecución única
async def indexar_reglamento():
    """Ejecutar para cargar el reglamento a la base vectorizada."""
    procesador = ProcesadorReglamentoTranseunte()
    await procesador.procesar()


if __name__ == "__main__":
    import asyncio
    asyncio.run(indexar_reglamento())
