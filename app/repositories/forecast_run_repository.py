from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.models.forecast_run import ForecastRun

RUN_STATUS_RUNNING = "running"
RUN_STATUS_COMPLETED = "completed"
RUN_STATUS_COMPLETED_ERRORS = "completed_errors"
RUN_STATUS_FAILED = "failed"
STATUS_MAX_LENGTH = 20
ERROR_SUMMARY_MAX_LENGTH = 2000


class ForecastRunRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        provider: str,
        *,
        requested_days: int,
        target_scope: str,
        target_scope_value: str | None = None,
        status: str = RUN_STATUS_RUNNING,
        total_municipios_alvo: int = 0,
        status_message: str | None = None,
    ) -> ForecastRun:
        now = datetime.now(timezone.utc)
        run = ForecastRun(
            provider=provider,
            started_at=now,
            status=self._normalize_status(status),
            requested_days=requested_days,
            target_scope=target_scope,
            target_scope_value=target_scope_value,
            total_municipios_alvo=total_municipios_alvo,
            total_municipios_processados=0,
            total_municipios_sucesso=0,
            total_municipios_falha=0,
            progress_percent=0.0,
            status_message=status_message,
            last_heartbeat_at=now,
            total_registros_salvos=0,
            created_at=now,
        )
        self.db.add(run)
        self.db.flush()
        return run

    def update_progress(
        self,
        *,
        run_id: int,
        total_municipios_alvo: int,
        total_municipios_processados: int,
        total_municipios_sucesso: int,
        total_municipios_falha: int,
        total_registros_salvos: int,
        progress_percent: float,
        status_message: str | None,
    ) -> ForecastRun:
        run = self.get(run_id)
        if not run:
            raise ValueError(f"Run {run_id} nao encontrada para atualizacao.")
        run.total_municipios_alvo = total_municipios_alvo
        run.total_municipios_processados = total_municipios_processados
        run.total_municipios_sucesso = total_municipios_sucesso
        run.total_municipios_falha = total_municipios_falha
        run.total_registros_salvos = total_registros_salvos
        run.progress_percent = progress_percent
        run.status_message = status_message
        run.last_heartbeat_at = datetime.now(timezone.utc)
        self.db.add(run)
        self.db.flush()
        return run

    def finalize(
        self,
        run: ForecastRun,
        status: str,
        total_municipios_alvo: int,
        total_municipios_processados: int,
        total_municipios_sucesso: int,
        total_municipios_falha: int,
        total_registros_salvos: int,
        progress_percent: float,
        status_message: str | None = None,
        erro: str | None = None,
    ) -> ForecastRun:
        run.status = self._normalize_status(status)
        run.finished_at = datetime.now(timezone.utc)
        run.total_municipios_alvo = total_municipios_alvo
        run.total_municipios_processados = total_municipios_processados
        run.total_municipios_sucesso = total_municipios_sucesso
        run.total_municipios_falha = total_municipios_falha
        run.progress_percent = progress_percent
        run.status_message = status_message
        run.last_heartbeat_at = run.finished_at
        run.total_registros_salvos = total_registros_salvos
        run.erro = self._normalize_error(erro)
        self.db.add(run)
        self.db.flush()
        return run

    def finalize_with_fallback(
        self,
        run_id: int,
        status: str,
        total_municipios_alvo: int,
        total_municipios_processados: int,
        total_municipios_sucesso: int,
        total_municipios_falha: int,
        total_registros_salvos: int,
        progress_percent: float,
        status_message: str | None = None,
        erro: str | None = None,
    ) -> ForecastRun:
        try:
            run = self.get(run_id)
            if not run:
                raise ValueError(f"Run {run_id} nao encontrada para finalizacao.")
            return self.finalize(
                run=run,
                status=status,
                total_municipios_alvo=total_municipios_alvo,
                total_municipios_processados=total_municipios_processados,
                total_municipios_sucesso=total_municipios_sucesso,
                total_municipios_falha=total_municipios_falha,
                total_registros_salvos=total_registros_salvos,
                progress_percent=progress_percent,
                status_message=status_message,
                erro=erro,
            )
        except Exception:
            self.db.rollback()
            self.db.execute(
                text(
                    """
                    update forecast_runs
                    set status = :status,
                        finished_at = :finished_at,
                        total_municipios_alvo = :total_municipios_alvo,
                        total_municipios_processados = :total_municipios_processados,
                        total_municipios_sucesso = :total_municipios_sucesso,
                        total_municipios_falha = :total_municipios_falha,
                        progress_percent = :progress_percent,
                        status_message = :status_message,
                        last_heartbeat_at = :last_heartbeat_at,
                        total_registros_salvos = :total_registros_salvos,
                        erro = :erro
                    where id = :run_id
                    """
                ),
                {
                    "run_id": run_id,
                    "status": self._normalize_status(status),
                    "finished_at": datetime.now(timezone.utc),
                    "total_municipios_alvo": total_municipios_alvo,
                    "total_municipios_processados": total_municipios_processados,
                    "total_municipios_sucesso": total_municipios_sucesso,
                    "total_municipios_falha": total_municipios_falha,
                    "progress_percent": progress_percent,
                    "status_message": status_message,
                    "last_heartbeat_at": datetime.now(timezone.utc),
                    "total_registros_salvos": total_registros_salvos,
                    "erro": self._normalize_error(erro),
                },
            )
            self.db.commit()
            run = self.get(run_id)
            if not run:
                raise ValueError(f"Run {run_id} nao encontrada apos finalizacao de contingencia.")
            return run

    def get(self, run_id: int) -> ForecastRun | None:
        return self.db.scalar(select(ForecastRun).where(ForecastRun.id == run_id))

    def get_with_failures(self, run_id: int) -> ForecastRun | None:
        stmt = (
            select(ForecastRun)
            .options(selectinload(ForecastRun.failures))
            .where(ForecastRun.id == run_id)
        )
        return self.db.scalar(stmt)

    def list_recent(self, limit: int = 10) -> list[ForecastRun]:
        stmt = (
            select(ForecastRun)
            .options(selectinload(ForecastRun.failures))
            .order_by(ForecastRun.started_at.desc())
            .limit(limit)
        )
        return self.db.scalars(stmt).all()

    @staticmethod
    def _normalize_status(status: str) -> str:
        return status[:STATUS_MAX_LENGTH]

    @staticmethod
    def _normalize_error(erro: str | None) -> str | None:
        if not erro:
            return None
        return erro[:ERROR_SUMMARY_MAX_LENGTH]
