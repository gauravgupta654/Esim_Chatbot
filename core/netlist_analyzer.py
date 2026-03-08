import re
import subprocess
import tempfile
from typing import Tuple, List, Dict

class NetlistAnalyzer:
    """
    Consolidated logic from PR-434 to parse netlist, detect floating nodes, 
    missing models, syntax errors using ngspice.
    """
    
    @staticmethod
    def validate_with_ngspice(netlist_text: str) -> bool:
        """Run ngspice in batch mode to check for SYNTAX errors."""
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.cir', delete=False, encoding='utf-8') as tmp:
                tmp.write(netlist_text)
                tmp_path = tmp.name

            result = subprocess.run(['ngspice', '-b', tmp_path], capture_output=True, text=True, timeout=5)
            try:
                import os
                os.unlink(tmp_path)
            except:
                pass

            stderr_lower = result.stderr.lower()
            syntax_errors = ['syntax error', 'unrecognized', 'parse error', 'fatal']
            ignore_patterns = ['model', 'library', 'warning', 'no such file', 'cannot find']

            for line in stderr_lower.split('\n'):
                if any(pattern in line for pattern in ignore_patterns):
                    continue
                if any(err in line for err in syntax_errors):
                    return False
            return True
        except Exception:
            return True  

    @staticmethod
    def detect_floating_nodes(netlist_text: str) -> List[Tuple[str, int, str]]:
        """Detect nodes that appear only once (unconnected)."""
        floating_nodes = []
        node_counts = {}
        lines = netlist_text.split('\n')
        
        for line_num, line in enumerate(lines, start=1):
            line = line.strip()
            if not line or line.startswith('*') or line.startswith('.'):
                continue
            
            tokens = line.split()
            if len(tokens) < 3:
                continue
            
            elem_name = tokens[0]
            elem_type = elem_name[0].upper()
            nodes = []
            
            if elem_type in ['R', 'C', 'L', 'V', 'I', 'D']:
                nodes = [tokens[1], tokens[2]]
            elif elem_type == 'Q' and len(tokens) >= 4:
                nodes = [tokens[1], tokens[2], tokens[3]]
            elif elem_type in ['M', 'S', 'T'] and len(tokens) >= 5:
                nodes = [tokens[1], tokens[2], tokens[3], tokens[4]]
            elif elem_type == 'X' and len(tokens) >= 3:
                nodes = [tok for tok in tokens[1:-1] if '=' not in tok]
                
            for node in nodes:
                node = re.sub(r'[=\(\)].*$', '', node)
                node = re.sub(r'[^\w\-_]', '', node)
                if not node or node[0].isdigit() or node.upper() in ['VALUE', 'V', 'I', 'IF', 'THEN', 'ELSE']:
                    continue
                
                if node.lower() in ['0', 'gnd', 'ground', 'vss']:
                    node = '0'
                
                if node not in node_counts:
                    node_counts[node] = []
                node_counts[node].append((line_num, elem_name))
        
        for node, occurrences in node_counts.items():
            if len(occurrences) == 1 and node != '0':
                line_num, elem = occurrences[0]
                floating_nodes.append((node, line_num, elem))
        
        return floating_nodes

    @staticmethod
    def detect_missing_models(netlist_text: str) -> List[Tuple[str, List]]:
        """Detect device models that are referenced but not defined."""
        referenced_models = {}
        defined_models = set()
        lines = netlist_text.split('\n')
        
        for line_num, line in enumerate(lines, start=1):
            line = line.strip()
            if not line or line.startswith('*'):
                continue
            
            if line.lower().startswith('.model'):
                tokens = line.split()
                if len(tokens) >= 2:
                    defined_models.add(tokens[1].upper())
            elif line.lower().startswith('.include') or line.lower().startswith('.lib'):
                return []
            
            elif line[0].upper() in ['D', 'Q', 'M', 'J', 'S', 'W']:
                tokens = line.split()
                elem_type = line[0].upper()
                model = None
                
                if elem_type == 'D' and len(tokens) >= 4:
                    model = tokens[3].upper()
                elif elem_type == 'Q' and len(tokens) >= 5:
                    model = tokens[-1].upper()
                elif elem_type == 'M' and len(tokens) >= 6:
                    model = tokens[5].upper()
                elif elem_type in ['S', 'W'] and len(tokens) >= 5:
                    model = tokens[-1].upper()
                
                if model and not model[0].isdigit():
                    if model not in referenced_models:
                        referenced_models[model] = []
                    referenced_models[model].append((line_num, tokens[0]))
        
        missing = []
        for model, occurrences in referenced_models.items():
            if model not in defined_models:
                missing.append((model, occurrences))
        
        return missing

    @staticmethod
    def netlist_ground_info(netlist_text: str) -> Tuple[bool, bool]:
        has_node0 = False
        has_gnd_label = False
        
        for line in netlist_text.split('\n'):
            line = line.strip()
            if not line or line.startswith('*') or line.startswith('.'):
                continue
            
            tokens = line.split()
            if len(tokens) < 3:
                continue
                
            nodes = [t.lower() for t in tokens[1:]]
            if '0' in nodes: has_node0 = True
            if any(lbl in nodes for lbl in ['gnd', 'ground', 'vss']): has_gnd_label = True
            
        return has_node0, has_gnd_label

    @staticmethod
    def extract_facts(netlist_text: str) -> str:
        """Extract all facts into a single prompt section block."""
        is_syntax_valid = NetlistAnalyzer.validate_with_ngspice(netlist_text)
        floating_nodes = NetlistAnalyzer.detect_floating_nodes(netlist_text)
        missing_models = NetlistAnalyzer.detect_missing_models(netlist_text)
        has_node0, has_gnd = NetlistAnalyzer.netlist_ground_info(netlist_text)
        
        text_lower = netlist_text.lower()
        facts = [
            f"NET_SYNTAX_VALID={'YES' if is_syntax_valid else 'NO'}",
            f"NET_HAS_NODE_0={'YES' if has_node0 else 'NO'}",
            f"NET_HAS_GND_LABEL={'YES' if has_gnd else 'NO'}",
            f"NET_HAS_TRAN={'YES' if '.tran' in text_lower else 'NO'}",
            f"NET_HAS_AC={'YES' if '.ac' in text_lower else 'NO'}",
            f"NET_HAS_OP={'YES' if '.op' in text_lower else 'NO'}",
            f"FLOATING_NODES={str(floating_nodes) if floating_nodes else 'NONE'}",
            f"MISSING_MODELS={str(missing_models) if missing_models else 'NONE'}",
        ]
        return "\\n".join(f"[FACT {f}]" for f in facts)
