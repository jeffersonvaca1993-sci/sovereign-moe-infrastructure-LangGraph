from typing import Dict, Any, List
from src.core.protocolos import SenalAgente

# ==============================================================================
# ROUTER
# ==============================================================================
def router_node(state: SenalAgente) -> Dict[str, Any]:
    print("--- 🧠 Router Intelligent Check ---")
    config = state.instruccion.configuracion_negocio
    
    # Logic: Read config or ask LLM to decide experts
    experts_to_call = config.get("experts", ["EXPERTO_PRUEBA"])
    
    return {"analysis": [], "next_step": "fan_out"}

# ==============================================================================
# EXPERT STUB (Generic)
# ==============================================================================
def expert_node(state: SenalAgente, expert_id: str) -> Dict[str, Any]:
    print(f"--- 🕵️ Expert Execution: {expert_id} ---")
    # Simulation of expert logic
    return {
        "analysis": [{
            "expert": expert_id,
            "result": f"Analysis complete by {expert_id}",
            "confidence": 0.99
        }]
    }

def experto_prueba_node(state: SenalAgente) -> Dict[str, Any]:
    return expert_node(state, "EXPERTO_PRUEBA")

def experto_legal_node(state: SenalAgente) -> Dict[str, Any]:
    return expert_node(state, "EXPERTO_LEGAL")

# ==============================================================================
# REDUCER (Fan-In)
# ==============================================================================
def reducer_node(state: SenalAgente) -> Dict[str, Any]:
    print("--- 🔗 Reducing Results ---")
    # Access analisis from SenalAgente
    analisis = state.analisis
    if analisis:
        combined_context = f"{analisis.intencion_detectada}: {analisis.respuesta_sugerida or ''}"
    else:
        combined_context = ""
    
    return {"context": {"expert_summary": combined_context}}

# ==============================================================================
# SYNTHESIZER
# ==============================================================================
def synthesizer_node(state: SenalAgente) -> Dict[str, Any]:
    print("--- 📝 Synthesizing Final Response ---")
    
    # Access from SenalAgente Pydantic model
    analisis = state.analisis
    respuesta = analisis.respuesta_sugerida if analisis else "Prueba exitosa"
    
    response = f"Soy el experto. Un saludo al usuario. {respuesta}"
    
    return {"final_response": response}
