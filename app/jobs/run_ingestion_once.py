import argparse
from pathlib import Path

from app.db.session import SessionLocal
from app.services.ingestion_service import IngestionService


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa uma ingestao unica de previsoes.")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--uf", type=str, default=None)
    parser.add_argument("--codigo-ibge", type=str, default=None)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        result = IngestionService(db).execute(
            days=args.days,
            codigo_ibge=args.codigo_ibge,
            limit=args.limit,
            uf=args.uf,
        )
        print(
            {
                "run_id": result.run.id,
                "status": result.run.status,
                "municipios_processados": result.municipios_processados,
                "municipios_sucesso": result.municipios_sucesso,
                "municipios_falha": result.municipios_falha,
                "registros_salvos": result.registros_salvos,
                "erros": len(result.erros),
            }
        )
        if result.erros:
            log_path = Path("logs")
            log_path.mkdir(exist_ok=True)
            error_file = log_path / f"ingestion_run_{result.run.id}_errors.log"
            error_file.write_text("\n".join(result.erros), encoding="utf-8")
            print({"error_log": str(error_file)})
    finally:
        db.close()


if __name__ == "__main__":
    main()
