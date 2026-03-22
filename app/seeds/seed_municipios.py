import json
from pathlib import Path

from app.db.session import SessionLocal
from app.repositories.municipio_repository import MunicipioRepository


def run_seed() -> int:
    data_file = Path(__file__).resolve().parent / "data_municipios_exemplo.json"
    municipios = json.loads(data_file.read_text(encoding="utf-8"))

    db = SessionLocal()
    try:
        repository = MunicipioRepository(db)
        affected = repository.upsert_many(municipios)
        db.commit()
        return affected
    finally:
        db.close()


if __name__ == "__main__":
    affected = run_seed()
    print(f"Seed concluido. Registros afetados: {affected}")
