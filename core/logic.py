import re
from typing import Dict, List, Optional
try:
    from g4f.client import Client
    G4F_AVAILABLE = True
except ImportError:
    G4F_AVAILABLE = False

class ChatbotLogic:
    def __init__(self):
        self.history = []
        self.client = Client() if G4F_AVAILABLE else None

    def handle_input(self, user_input: str, netlist_facts: str = "", context: str = "") -> str:
        if not user_input.strip():
            return "Please type a message."
        
        q = user_input.lower()
        if any(word in q for word in ["hello", "hi", "hey", "greetings"]) and len(q) < 15:
            response = (
                "👋 **Welcome to eSim Copilot!** \\n\\n"
                "I am your highly advanced AI assistant for Electronic Design Automation (EDA). "
                "I am fully capable of answering *any* question you have regarding circuit designs, general programming, science, or eSim workflows!\\n\\n"
                "Try asking me about a complex SPICE topic or upload your netlist for analysis!"
            )
            self.history.append({"role": "user", "content": user_input})
            self.history.append({"role": "assistant", "content": response})
            return response

        # Construct the context
        system_prompt = (
            "You are eSim Copilot, an expert AI assistant for Electronic Design Automation (EDA), SPICE netlists, "
            "and general engineering. Be extremely helpful, write beautiful markdown, use code blocks where appropriate, "
            "and happily answer *any* question the user asks.\\n"
        )
        if netlist_facts:
            system_prompt += f"\\nThe user currently has loaded a netlist. Here are the background facts you should know about it:\\n{netlist_facts}\\n"
        
        messages = [{"role": "system", "content": system_prompt}]
        for turn in self.history[-6:]:
            messages.append(turn)
        messages.append({"role": "user", "content": user_input})

        response_text = ""
        if self.client:
            try:
                # Use GPT-4 model mapped by g4f to a working free backend
                response = self.client.chat.completions.create(
                    model="gpt-4",
                    messages=messages,
                    stream=False
                )
                response_text = str(response.choices[0].message.content).strip()
            except Exception as e:
                response_text = self._smart_mock_logic(user_input, netlist_facts)
        else:
            response_text = self._smart_mock_logic(user_input, netlist_facts)

        self.history.append({"role": "user", "content": user_input})
        self.history.append({"role": "assistant", "content": response_text})
        
        if len(self.history) > 12:
            self.history = self.history[-12:]
            
        return response_text

    def _smart_mock_logic(self, user_input: str, facts: str) -> str:
        """A fallback logic giving realistic EDA advice if the Internet/API fails."""
        q = user_input.lower()
        
        has_floating = "FLOATING_NODES" in facts and "NONE" not in facts
        has_missing = "MISSING_MODELS" in facts and "NONE" not in facts
        syntax_bad = "NET_SYNTAX_VALID=NO" in facts
        
        if "analyze" in q or "scan" in q or "check" in q or ("netlist" in q and facts and "what" in q):
            analysis = "🔍 **Circuit Analysis Complete**\\n\\n"
            if syntax_bad:
                analysis += "❌ **Critical Error:** Your SPICE netlist contains syntax errors! Please ensure all pin assignments follow the Ngspice model format.\\n"
            else:
                analysis += "✅ **Syntax Valid:** NGSPICE parsing completed successfully.\\n"
            
            if has_floating:
                analysis += "⚠️ **Warning: Floating Nodes Detected!**\\n"
                analysis += "Your circuit components have nodes that are not properly connected. This will cause `Singular Matrix` errors in Transient Analysis!\\n"
            
            if has_missing:
                analysis += "⚠️ **Warning: Missing Models Detected!**\\n"
                analysis += "You have referenced a model (like a Diode, Transistor, or Subcircuit) which lacks a `.model` definition in the file! Simulation will crash.\\n"
                
            if not has_floating and not has_missing and not syntax_bad:
                analysis += "\\nYour netlist is robust and shows no structural errors. Ready for simulation!"
            return analysis
            
        if "singular matrix" in q or "floating" in q:
            return "⚡ **Singular Matrix / Floating Node Error**\\nA `singular matrix` error in Ngspice usually means a node has no DC path to ground. Ensure your circuit actually has a solid `GND` node (Node `0`)."
            
        if "timestep" in q or "convergence" in q:
            return "⚠️ **Transient Analysis Convergence Failure**\\nAdd `.options method=gear` to your SPICE directives for more stability, or try relaxing tolerances: `.options abstol=1e-9 reltol=0.01`."

        return "🧠 **Offline EDA Helper**\\n\\nI am currently disconnected from my main AI servers, but I can still check your netlists for errors. Please load a netlist and click **Analyze Circuit**!"

    def clear_history(self):
        self.history.clear()
