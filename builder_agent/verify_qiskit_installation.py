import importlib

def check_qiskit_aer():
    result = {
        "status": "unavailable",
        "backend_type": None,
        "fallback_triggered": False,
        "error": None
    }

    try:
        aer_module = importlib.import_module("qiskit")
        aer_backend = getattr(aer_module, "Aer", None)
        if aer_backend:
            result["status"] = "available"
            result["backend_type"] = "qiskit (embedded)"
        else:
            raise ImportError("Aer not found in qiskit")
    except ImportError:
        try:
            aer_module = importlib.import_module("qiskit_aer")
            aer_backend = getattr(aer_module, "Aer", None)
            if aer_backend:
                result["status"] = "available"
                result["backend_type"] = "qiskit-aer (standalone)"
                result["fallback_triggered"] = True
            else:
                raise ImportError("Aer not found in qiskit_aer")
        except Exception as e:
            result["error"] = str(e)

    return result

if __name__ == "__main__":
    status = check_qiskit_aer()
    print("Quantum Backend Status:")
    for k, v in status.items():
        print(f"{k}: {v}")
