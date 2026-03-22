import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ProviderError
from app.models.forecast_run import ForecastRun
from app.repositories.forecast_run_failure_repository import ForecastRunFailureRepository
from app.repositories.forecast_repository import ForecastRepository
from app.repositories.forecast_run_repository import (
    ForecastRunRepository,
    RUN_STATUS_COMPLETED,
    RUN_STATUS_COMPLETED_ERRORS,
    RUN_STATUS_FAILED,
)
from app.repositories.municipio_repository import MunicipioRepository
from app.services.providers.base import WeatherProvider
from app.services.providers.open_meteo import OpenMeteoProvider

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class MunicipioFailureDetail:
    municipio_id: int
    codigo_ibge: str
    municipio_nome: str
    uf: str
    attempts: int
    retry_passes: int
    transient: bool
    error_message: str


@dataclass(slots=True)
class IngestionResult:
    run: ForecastRun
    municipios_processados: int
    municipios_sucesso: int
    municipios_falha: int
    registros_salvos: int
    erros: list[str]


class IngestionService:
    def __init__(
        self,
        db: Session,
        provider: WeatherProvider | None = None,
        *,
        settings: Settings | None = None,
        sleep_fn=None,
        municipio_repository: MunicipioRepository | None = None,
        forecast_repository: ForecastRepository | None = None,
        run_repository: ForecastRunRepository | None = None,
        failure_repository: ForecastRunFailureRepository | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.provider = provider or OpenMeteoProvider()
        self.sleep_fn = sleep_fn or time.sleep
        self.municipio_repository = municipio_repository or MunicipioRepository(db)
        self.forecast_repository = forecast_repository or ForecastRepository(db)
        self.run_repository = run_repository or ForecastRunRepository(db)
        self.failure_repository = failure_repository or ForecastRunFailureRepository(db)

    def list_recent_runs(self, limit: int = 10):
        return self.run_repository.list_recent(limit=limit)

    def get_run_details(self, run_id: int):
        return self.run_repository.get_with_failures(run_id)

    def execute(
        self,
        days: int = 7,
        codigo_ibge: str | None = None,
        limit: int | None = None,
        uf: str | None = None,
    ) -> IngestionResult:
        total_municipios = 0
        total_sucesso = 0
        total_falha = 0
        total_salvos = 0
        erros: list[str] = []
        fatal_error: str | None = None
        status_message = "Inicializando ingestao."
        target_scope, target_scope_value = self._resolve_scope_metadata(
            codigo_ibge=codigo_ibge,
            limit=limit,
            uf=uf,
        )
        run = self.run_repository.create(
            provider=self.provider.name,
            requested_days=days,
            target_scope=target_scope,
            target_scope_value=target_scope_value,
            status_message=status_message,
        )
        self.db.commit()

        logger.info(
            "Ingestao iniciada. run_id=%s provider=%s dias=%s escopo=%s escopo_valor=%s",
            run.id,
            self.provider.name,
            days,
            target_scope,
            target_scope_value,
        )

        try:
            municipios = self._resolve_target_municipios(codigo_ibge=codigo_ibge, limit=limit, uf=uf)
            total_alvo = len(municipios)
            status_message = f"Processando municipios. total_alvo={total_alvo}"
            self.run_repository.update_progress(
                run_id=run.id,
                total_municipios_alvo=total_alvo,
                total_municipios_processados=0,
                total_municipios_sucesso=0,
                total_municipios_falha=0,
                total_registros_salvos=0,
                progress_percent=self._calculate_progress_percent(0, total_alvo),
                status_message=status_message,
            )
            self.db.commit()
            logger.info(
                "Escopo da ingestao resolvido. run_id=%s municipios_alvo=%s",
                run.id,
                total_alvo,
            )
            failed_municipios: list = []

            for municipio in municipios:
                total_municipios += 1
                success, records_saved, failure_detail = self._process_municipio(
                    run_id=run.id,
                    municipio=municipio,
                    days=days,
                    retry_pass=1,
                )
                total_salvos += records_saved
                if success:
                    total_sucesso += 1
                else:
                    total_falha += 1
                    failed_municipios.append(municipio)
                self._persist_run_progress(
                    run_id=run.id,
                    total_alvo=total_alvo,
                    total_processados=total_municipios,
                    total_sucesso=total_sucesso,
                    total_falha=total_falha,
                    total_salvos=total_salvos,
                    status_message=(
                        f"Processando municipios. ultimo={municipio.codigo_ibge} "
                        f"sucesso={success} processados={total_municipios}/{total_alvo}"
                    ),
                )
                logger.info(
                    "Progresso da ingestao. run_id=%s processados=%s/%s sucesso=%s falha=%s registros=%s progresso=%.2f",
                    run.id,
                    total_municipios,
                    total_alvo,
                    total_sucesso,
                    total_falha,
                    total_salvos,
                    self._calculate_progress_percent(total_municipios, total_alvo),
                )

            if failed_municipios:
                logger.warning(
                    "Reprocessando municipios falhos da ingestao. run_id=%s pendentes=%s",
                    run.id,
                    len(failed_municipios),
                )
                still_failed: list = []
                recovered = 0
                for municipio in failed_municipios:
                    success, records_saved, failure_detail = self._process_municipio(
                        run_id=run.id,
                        municipio=municipio,
                        days=days,
                        retry_pass=2,
                    )
                    total_salvos += records_saved
                    if success:
                        recovered += 1
                        total_sucesso += 1
                        total_falha -= 1
                    else:
                        still_failed.append(municipio)
                        if failure_detail:
                            message = self._build_failure_message(failure_detail)
                            if message not in erros:
                                erros.append(message)
                    self._persist_run_progress(
                        run_id=run.id,
                        total_alvo=total_alvo,
                        total_processados=total_municipios,
                        total_sucesso=total_sucesso,
                        total_falha=total_falha,
                        total_salvos=total_salvos,
                        status_message=(
                            f"Reprocessamento concluido para {municipio.codigo_ibge}. "
                            f"falhas_pendentes={total_falha}"
                        ),
                    )
                logger.warning(
                    "Reprocessamento da ingestao finalizado. run_id=%s recuperados=%s falhas_pendentes=%s",
                    run.id,
                    recovered,
                    len(still_failed),
                )
        except Exception as exc:
            self.db.rollback()
            fatal_error = f"Falha fatal na execucao da ingestao: {exc}"
            logger.exception(fatal_error)
        finally:
            final_status = self._resolve_final_status(
                total_sucesso=total_sucesso,
                total_falha=total_falha,
                fatal_error=fatal_error,
            )
            total_alvo = total_municipios if fatal_error and total_municipios > 0 else (
                len(municipios) if "municipios" in locals() else total_municipios
            )
            final_progress = self._calculate_progress_percent(
                total_municipios if not fatal_error else min(total_municipios, total_alvo),
                total_alvo,
                final=not fatal_error,
            )
            error_summary = self._build_error_summary(
                total_sucesso=total_sucesso,
                total_falha=total_falha,
                erros=erros,
                fatal_error=fatal_error,
            )
            status_message = self._build_final_status_message(
                status=final_status,
                total_sucesso=total_sucesso,
                total_falha=total_falha,
                total_salvos=total_salvos,
                finished_at=datetime.now(timezone.utc),
            )
            run = self.run_repository.finalize_with_fallback(
                run_id=run.id,
                status=final_status,
                total_municipios_alvo=total_alvo,
                total_municipios_processados=total_municipios,
                total_municipios_sucesso=total_sucesso,
                total_municipios_falha=total_falha,
                total_registros_salvos=total_salvos,
                progress_percent=final_progress,
                status_message=status_message,
                erro=error_summary,
            )
            logger.info(
                "Resumo final da ingestao. run_id=%s status=%s alvo=%s processados=%s sucesso=%s falha=%s registros=%s progresso=%.2f erros=%s",
                run.id,
                final_status,
                total_alvo,
                total_municipios,
                total_sucesso,
                total_falha,
                total_salvos,
                final_progress,
                len(erros),
            )

        return IngestionResult(
            run=run,
            municipios_processados=total_municipios,
            municipios_sucesso=total_sucesso,
            municipios_falha=total_falha,
            registros_salvos=total_salvos,
            erros=erros,
        )

    def _process_municipio(self, *, run_id: int, municipio, days: int, retry_pass: int) -> tuple[bool, int, MunicipioFailureDetail | None]:
        attempts = 0
        last_exc: Exception | None = None

        while attempts < self.settings.ingestion_retry_attempts:
            attempts += 1
            try:
                records = self.provider.fetch_daily_forecast(
                    latitude=municipio.latitude,
                    longitude=municipio.longitude,
                    days=days,
                )
                payload = [
                    {
                        "municipio_id": municipio.id,
                        "run_id": run_id,
                        "forecast_date": item.forecast_date,
                        "temp_min": item.temp_min,
                        "temp_max": item.temp_max,
                        "precipitation_sum_mm": item.precipitation_sum_mm,
                        "precipitation_probability_max": item.precipitation_probability_max,
                        "wind_speed_max": item.wind_speed_max,
                        "weather_code": item.weather_code,
                        "source_provider": self.provider.name,
                        "collected_at": item.collected_at,
                    }
                    for item in records
                ]
                saved = self.forecast_repository.upsert_many(payload)
                self.failure_repository.mark_resolved(run_id=run_id, municipio_id=municipio.id)
                self.db.commit()
                logger.info(
                    "Forecast persistido para municipio=%s uf=%s registros=%s tentativas=%s fase=%s",
                    municipio.nome,
                    municipio.uf,
                    len(payload),
                    attempts,
                    retry_pass,
                )
                return True, saved, None
            except Exception as exc:
                self.db.rollback()
                last_exc = exc
                transient = self._is_transient_error(exc)
                logger.warning(
                    "Falha na ingestao do municipio=%s uf=%s tentativa=%s/%s fase=%s transient=%s erro=%s",
                    municipio.codigo_ibge,
                    municipio.uf,
                    attempts,
                    self.settings.ingestion_retry_attempts,
                    retry_pass,
                    transient,
                    exc,
                )
                if attempts >= self.settings.ingestion_retry_attempts or not transient:
                    break
                self.sleep_fn(self._calculate_backoff(attempts))

        assert last_exc is not None
        failure_detail = MunicipioFailureDetail(
            municipio_id=municipio.id,
            codigo_ibge=municipio.codigo_ibge,
            municipio_nome=municipio.nome,
            uf=municipio.uf,
            attempts=attempts,
            retry_passes=retry_pass,
            transient=self._is_transient_error(last_exc),
            error_message=str(last_exc),
        )
        self.failure_repository.upsert_failure(
            run_id=run_id,
            municipio_id=municipio.id,
            codigo_ibge=municipio.codigo_ibge,
            municipio_nome=municipio.nome,
            uf=municipio.uf,
            attempts=attempts,
            retry_passes=retry_pass,
            transient=failure_detail.transient,
            error_message=failure_detail.error_message,
        )
        self.db.commit()
        logger.error(
            "Municipio permaneceu com falha apos tentativas. run_id=%s municipio=%s fase=%s tentativas=%s transient=%s erro=%s",
            run_id,
            municipio.codigo_ibge,
            retry_pass,
            attempts,
            failure_detail.transient,
            failure_detail.error_message,
        )
        return False, 0, failure_detail

    def _get_target_municipio(self, codigo_ibge: str):
        municipio = self.municipio_repository.get_by_codigo_ibge(codigo_ibge)
        if not municipio:
            raise ValueError("Municipio alvo nao encontrado para o codigo IBGE informado.")
        return municipio

    def _resolve_target_municipios(
        self,
        codigo_ibge: str | None,
        limit: int | None,
        uf: str | None,
    ):
        if codigo_ibge:
            return [self._get_target_municipio(codigo_ibge)]

        normalized_limit = None
        if limit is not None:
            if limit < 1:
                raise ValueError("O parametro 'limit' deve ser maior que zero.")
            normalized_limit = limit

        if uf and len(uf) != 2:
            raise ValueError("O parametro 'uf' deve conter 2 caracteres.")

        return self.municipio_repository.list_active_filtered(limit=normalized_limit, uf=uf)

    @staticmethod
    def _resolve_scope_metadata(
        *,
        codigo_ibge: str | None,
        limit: int | None,
        uf: str | None,
    ) -> tuple[str, str | None]:
        if codigo_ibge:
            return "municipio", codigo_ibge
        if uf:
            return "uf", uf.upper()
        if limit is not None:
            return "limitado", str(limit)
        return "all", None

    def _persist_run_progress(
        self,
        *,
        run_id: int,
        total_alvo: int,
        total_processados: int,
        total_sucesso: int,
        total_falha: int,
        total_salvos: int,
        status_message: str,
    ) -> None:
        self.run_repository.update_progress(
            run_id=run_id,
            total_municipios_alvo=total_alvo,
            total_municipios_processados=total_processados,
            total_municipios_sucesso=total_sucesso,
            total_municipios_falha=total_falha,
            total_registros_salvos=total_salvos,
            progress_percent=self._calculate_progress_percent(total_processados, total_alvo),
            status_message=status_message,
        )
        self.db.commit()

    @staticmethod
    def _calculate_progress_percent(processed: int, total: int, final: bool = False) -> float:
        if total <= 0:
            return 100.0 if final else 0.0
        if final and processed >= total:
            return 100.0
        return round(min(processed / total, 1.0) * 100, 2)

    def _resolve_final_status(self, *, total_sucesso: int, total_falha: int, fatal_error: str | None) -> str:
        if fatal_error:
            return RUN_STATUS_FAILED
        if total_falha > 0 and total_sucesso == 0:
            return RUN_STATUS_FAILED
        if total_falha > 0:
            return RUN_STATUS_COMPLETED_ERRORS
        return RUN_STATUS_COMPLETED

    @staticmethod
    def _is_transient_error(exc: Exception) -> bool:
        return isinstance(exc, ProviderError) and exc.transient

    def _calculate_backoff(self, attempt: int) -> float:
        return self.settings.ingestion_retry_backoff_seconds * attempt

    @staticmethod
    def _build_failure_message(failure_detail: MunicipioFailureDetail) -> str:
        return (
            f"Falha no municipio {failure_detail.codigo_ibge} "
            f"({failure_detail.municipio_nome}/{failure_detail.uf}) "
            f"apos {failure_detail.attempts} tentativa(s) na fase {failure_detail.retry_passes}: "
            f"{failure_detail.error_message}"
        )

    @staticmethod
    def _build_error_summary(
        *,
        total_sucesso: int,
        total_falha: int,
        erros: list[str],
        fatal_error: str | None,
    ) -> str | None:
        parts: list[str] = []
        if fatal_error:
            parts.append(fatal_error)
        if total_falha > 0:
            parts.append(
                f"Resumo da run: municipios_ok={total_sucesso} municipios_falha={total_falha}."
            )
        if erros:
            parts.append(f"Falhas por municipio: {len(erros)}.")
            parts.extend(erros[:10])
            if len(erros) > 10:
                parts.append(f"... e mais {len(erros) - 10} falhas.")
        if not parts:
            return None
        return " | ".join(parts)

    @staticmethod
    def _build_final_status_message(
        *,
        status: str,
        total_sucesso: int,
        total_falha: int,
        total_salvos: int,
        finished_at: datetime,
    ) -> str:
        return (
            f"Run finalizada em {finished_at.isoformat()} com status={status}, "
            f"municipios_sucesso={total_sucesso}, municipios_falha={total_falha}, "
            f"registros_salvos={total_salvos}."
        )
