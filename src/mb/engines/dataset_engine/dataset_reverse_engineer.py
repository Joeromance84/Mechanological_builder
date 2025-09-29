# src/mb/engines/dataset_engine/dataset_reverse_engineer.py
import json
from pathlib import Path
from typing import List, Dict, Any

def reverse_engineer_datasets(dataset_dir: str = "metadata/datasets") -> List[Dict[str, Any]]:
    samples: List[Dict[str, Any]] = []
    p = Path(dataset_dir)
    if not p.exists():
        return samples
    for fp in p.glob("*.jsonl"):
        with fp.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line: continue
                try:
                    rec = json.loads(line)
                    samples.append({
                        "instruction": rec.get("input",""),
                        "response": rec.get("output",""),
                        "source_stream": rec.get("stream",""),
                        "timestamp": rec.get("timestamp",""),
                        "meta": rec.get("meta",{}),
                    })
                except Exception:
                    continue
    return samples

def export_to_training_format(samples, output_path: str = "metadata/datasets/training_data.json") -> str:
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(samples, f, indent=2, ensure_ascii=False)
    return output_path
