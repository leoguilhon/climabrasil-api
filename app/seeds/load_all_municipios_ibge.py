from __future__ import annotations

import math
from collections.abc import Iterable

import httpx

from app.db.session import SessionLocal
from app.repositories.municipio_repository import MunicipioRepository

LOCALIDADES_URL = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"
MALHAS_URL = (
    "https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR"
    "?intrarregiao=municipio&formato=application/vnd.geo+json&qualidade=minima"
)

# Em 2026-03-21 a API agregada de malhas do IBGE não retorna a geometria de
# Boa Esperança do Norte/MT (5101837). Mantemos um fallback explícito para
# permitir a carga completa até que a malha oficial volte a responder.
COORDINATE_FALLBACKS: dict[str, tuple[float, float]] = {
    "5101837": (-12.5561, -55.7211),
}


def fetch_localidades(client: httpx.Client) -> list[dict]:
    response = client.get(LOCALIDADES_URL)
    response.raise_for_status()
    return response.json()


def fetch_malhas(client: httpx.Client) -> dict:
    response = client.get(MALHAS_URL)
    response.raise_for_status()
    return response.json()


def centroid_from_geometry(geometry: dict) -> tuple[float, float]:
    geometry_type = geometry["type"]
    coordinates = geometry["coordinates"]

    if geometry_type == "Polygon":
        lon, lat, _ = centroid_from_polygon(coordinates)
        return lat, lon

    if geometry_type == "MultiPolygon":
        total_area = 0.0
        centroid_x = 0.0
        centroid_y = 0.0

        for polygon in coordinates:
            lon, lat, area = centroid_from_polygon(polygon)
            if area <= 0:
                continue
            total_area += area
            centroid_x += lon * area
            centroid_y += lat * area

        if total_area <= 0:
            return fallback_average_point(iter_points(coordinates))

        return centroid_y / total_area, centroid_x / total_area

    return fallback_average_point(iter_points(coordinates))


def centroid_from_polygon(rings: list[list[list[float]]]) -> tuple[float, float, float]:
    if not rings:
        raise ValueError("Polygon sem aneis.")

    lon, lat, area = centroid_from_ring(rings[0])
    if area <= 0:
        lat, lon = fallback_average_point(rings[0])
        return lon, lat, 0.0
    return lon, lat, area


def centroid_from_ring(points: list[list[float]]) -> tuple[float, float, float]:
    if len(points) < 4:
        raise ValueError("Anel invalido para calculo de centroide.")

    signed_area = 0.0
    centroid_x = 0.0
    centroid_y = 0.0

    for index in range(len(points) - 1):
        x0, y0 = points[index]
        x1, y1 = points[index + 1]
        cross = x0 * y1 - x1 * y0
        signed_area += cross
        centroid_x += (x0 + x1) * cross
        centroid_y += (y0 + y1) * cross

    signed_area *= 0.5
    area = abs(signed_area)

    if math.isclose(signed_area, 0.0, abs_tol=1e-12):
        lat, lon = fallback_average_point(points)
        return lon, lat, 0.0

    centroid_x /= 6.0 * signed_area
    centroid_y /= 6.0 * signed_area
    return centroid_x, centroid_y, area


def iter_points(coordinates) -> Iterable[tuple[float, float]]:
    if not coordinates:
        return []

    if isinstance(coordinates[0], (int, float)):
        lon, lat = coordinates[:2]
        return [(lon, lat)]

    flattened: list[tuple[float, float]] = []
    for item in coordinates:
        flattened.extend(iter_points(item))
    return flattened


def fallback_average_point(points) -> tuple[float, float]:
    flattened = list(iter_points(points))
    if not flattened:
        raise ValueError("Nao foi possivel calcular coordenadas para a geometria.")

    avg_lon = sum(lon for lon, _ in flattened) / len(flattened)
    avg_lat = sum(lat for _, lat in flattened) / len(flattened)
    return avg_lat, avg_lon


def extract_uf(localidade: dict) -> str:
    microrregiao = localidade.get("microrregiao")
    if microrregiao:
        return microrregiao["mesorregiao"]["UF"]["sigla"]
    return localidade["regiao-imediata"]["regiao-intermediaria"]["UF"]["sigla"]


def build_municipios_payload(localidades: list[dict], malhas: dict) -> list[dict]:
    feature_by_code = {
        feature["properties"]["codarea"]: feature["geometry"] for feature in malhas.get("features", [])
    }

    payload: list[dict] = []
    missing_coordinates: list[str] = []

    for localidade in localidades:
        codigo_ibge = str(localidade["id"])
        geometry = feature_by_code.get(codigo_ibge)

        if geometry:
            latitude, longitude = centroid_from_geometry(geometry)
        elif codigo_ibge in COORDINATE_FALLBACKS:
            latitude, longitude = COORDINATE_FALLBACKS[codigo_ibge]
        else:
            missing_coordinates.append(codigo_ibge)
            continue

        payload.append(
            {
                "codigo_ibge": codigo_ibge,
                "nome": localidade["nome"],
                "uf": extract_uf(localidade),
                "latitude": round(latitude, 6),
                "longitude": round(longitude, 6),
                "ativo": True,
            }
        )

    if missing_coordinates:
        raise RuntimeError(
            "Nao foi possivel determinar coordenadas para os municipios: "
            + ", ".join(sorted(missing_coordinates))
        )

    return payload


def run_import() -> int:
    with httpx.Client(timeout=180) as client:
        localidades = fetch_localidades(client)
        malhas = fetch_malhas(client)

    municipios_data = build_municipios_payload(localidades, malhas)

    db = SessionLocal()
    try:
        repository = MunicipioRepository(db)
        repository.upsert_many(municipios_data)
        db.commit()
        return len(municipios_data)
    finally:
        db.close()


if __name__ == "__main__":
    total = run_import()
    print(f"Importacao completa. Municipios carregados: {total}")
