from typing import Any, Dict, List
from mb.engines.dataset_engine.dataset_reverse_engineer import reverse_engineer_datasets, export_to_training_format
from mb.engines.dataset_engine.simulation_engine import simulate as _simulate

TRAINING_PATH = "metadata/datasets/training_data.json"
DEFAULT_DATASET_DIR = "metadata/datasets"

def reverse_engineering_adapter(arg: Any = None, **kwargs) -> Dict[str, Any]:
    """
    Adapter for 'dataset_engine.reverse_engineering' channel.
    Returns {'samples_count': int, 'training_path': str} or {'error': str}
    """
    try:
        dataset_dir = kwargs.get("dataset_dir") or (arg if isinstance(arg, str) else DEFAULT_DATASET_DIR)
        samples = reverse_engineer_datasets(dataset_dir=dataset_dir)
        training_path = export_to_training_format(samples, TRAINING_PATH)
        return {"samples_count": len(samples), "training_path": training_path}
    except Exception as err:
        return {"error": f"reverse_engineering_adapter error: {err}"}

async def simulation_adapter(arg: Any = None, **kwargs) -> Dict[str, Any]:
    """
    Adapter for 'simulation_engine.emergence' channel.
    Returns {'files': List[Dict[str, Any]]} or {'error': str}
    """
    try:
        samples_path = kwargs.get("samples_path") or (arg if isinstance(arg, str) else TRAINING_PATH)
        max_samples = kwargs.get("max_samples")
        if not isinstance(max_samples, int):
            max_samples = 10
        files: List[Dict[str, Any]] = await _simulate(samples_path=samples_path, max_samples=max_samples)
        return {"files": files}
    except Exception as err:
        return {"error": f"simulation_adapter error: {err}"}
