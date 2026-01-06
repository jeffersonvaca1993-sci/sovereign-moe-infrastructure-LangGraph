from langgraph.graph import StateGraph, END
from src.core.protocolos import SenalAgente
from .nodes.basic_nodes import (
    router_node, 
    experto_prueba_node, 
    experto_legal_node, 
    reducer_node, 
    synthesizer_node
)

def create_graph():
    workflow = StateGraph(SenalAgente)

    # 1. Add Nodes
    workflow.add_node("router", router_node)
    workflow.add_node("experto_prueba", experto_prueba_node)
    workflow.add_node("experto_legal", experto_legal_node)
    workflow.add_node("reducer", reducer_node)
    workflow.add_node("synthesizer", synthesizer_node)

    # 2. Add Edges
    # Start -> Router
    workflow.set_entry_point("router")

    # Router logic to switch
    def route_decision(state: SenalAgente):
        config = state.instruccion.configuracion_negocio
        experts = config.get("experts", ["EXPERTO_PRUEBA"])
        if "EXPERTO_PRUEBA" in experts:
            return "experto_prueba"
        elif "EXPERTO_LEGAL" in experts:
            return "experto_legal"
        else:
            return "experto_prueba"  # Default

    # Fan Out (Conditional)
    # Note: To do real parallel fan-out in LangGraph we use a different pattern (map-reduce style)
    # or specific parallel branches. For simplicity in this step, we route to one.
    # TODO: Implement true Parallel Fan-Out if multiple experts needed simultaneously.
    
    workflow.add_conditional_edges(
        "router",
        route_decision,
        {
            "experto_prueba": "experto_prueba",
            "experto_legal": "experto_legal"
        }
    )

    # Experts -> Reducer
    workflow.add_edge("experto_prueba", "reducer")
    workflow.add_edge("experto_legal", "reducer")

    # Reducer -> Synthesizer
    workflow.add_edge("reducer", "synthesizer")

    # Synthesizer -> End
    workflow.add_edge("synthesizer", END)

    return workflow.compile()
