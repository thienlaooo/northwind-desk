from pathlib import Path

from pydantic import BaseModel, ValidationError


class SeedError(Exception):
    pass


def load_seed[SeedModel: BaseModel](
    seed_dir: Path, service: str, model: type[SeedModel]
) -> SeedModel:
    path = seed_dir / f"{service}.json"
    try:
        raw = path.read_text()
    except FileNotFoundError as error:
        raise SeedError(f"Seed file {path} is missing") from error
    try:
        return model.model_validate_json(raw)
    except ValidationError as error:
        raise SeedError(f"Seed file {path} is invalid: {error}") from error
