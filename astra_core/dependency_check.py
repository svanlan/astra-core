"""Offline release preflight. Never loads credentials, AI weights, or production state."""

import argparse
import importlib
import json
import platform
import sys
from importlib import metadata


class DependencyError(Exception):
    pass


def validate_metadata(distributions, python_version):
    from packaging.specifiers import InvalidSpecifier, SpecifierSet
    from packaging.utils import canonicalize_name

    incompatible = []
    for distribution in distributions:
        requirement = distribution.metadata.get("Requires-Python")
        name = canonicalize_name(distribution.metadata.get("Name", "unknown"))
        if requirement:
            try:
                supported = SpecifierSet(requirement).contains(python_version, prereleases=True)
            except InvalidSpecifier:
                raise DependencyError(f"{name} has invalid Requires-Python metadata.") from None
            if not supported:
                incompatible.append(f"{name} {distribution.version} requires Python {requirement}")
    if incompatible:
        raise DependencyError("; ".join(incompatible))


def validate_profile(profile, python_version):
    from packaging.version import Version

    if profile not in ("core", "voice"):
        raise DependencyError("Profile must be core or voice.")
    if profile == "voice" and not Version("3.10") <= Version(python_version) < Version("3.13"):
        raise DependencyError("Kokoro 0.9.4 and Misaki 0.9.4 require Python >=3.10,<3.13.")


def check(profile, cpu_only=False):
    python_version = platform.python_version()
    validate_profile(profile, python_version)
    validate_metadata(metadata.distributions(), python_version)

    required = ["fastapi", "uvicorn", "httpx", "openai", "websockets", "packaging",
                "faster_whisper", "ctranslate2", "scipy.signal", "numpy", "av", "onnxruntime",
                "tokenizers"]
    for name in required:
        try:
            importlib.import_module(name)
        except Exception as error:
            raise DependencyError(f"Import failed for {name} ({type(error).__name__}).") from None

    import ctranslate2
    import numpy as np
    from scipy.signal import resample_poly

    if "int8" not in ctranslate2.get_supported_compute_types("cpu"):
        raise DependencyError("CTranslate2 CPU int8 support is unavailable.")
    if len(resample_poly(np.ones(160, dtype=np.float32), 3, 1)) != 480:
        raise DependencyError("SciPy CPU resampling failed.")

    versions = {name: metadata.version(name) for name in (
        "faster-whisper", "ctranslate2", "scipy", "numpy", "av", "onnxruntime", "tokenizers",
    )}
    if profile == "voice":
        try:
            import torch
            import spacy
            from kokoro import KPipeline
            from misaki.espeak import EspeakFallback

            if cpu_only and (torch.version.cuda is not None or getattr(torch.version, "hip", None)):
                raise DependencyError("The Ubuntu voice release requires CPU PyTorch.")
            if torch.ones(2, device="cpu").sum().item() != 2:
                raise DependencyError("PyTorch CPU tensor check failed.")
            if not spacy.load("en_core_web_sm")("ASTRA is ready."):
                raise DependencyError("spaCy English pipeline produced no tokens.")
            # Test the fallback explicitly, as Kokoro tolerates its initialization failure.
            EspeakFallback(british=True)
            pipeline = KPipeline(lang_code="b", repo_id="hexgrad/Kokoro-82M", model=False, device="cpu")
            results = list(pipeline("ASTRA is ready."))
            if not results or not results[0].phonemes:
                raise DependencyError("Kokoro phonemization produced no phonemes.")
        except DependencyError:
            raise
        except Exception as error:
            raise DependencyError(f"Voice preflight failed ({type(error).__name__}).") from None
        versions.update({name: metadata.version(name) for name in ("torch", "kokoro", "misaki", "spacy", "thinc")})
    return {"status": "ok", "profile": profile, "python": python_version, "packages": versions,
            "scope": "metadata, native imports, CPU operations; model inference not tested"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("core", "voice"), required=True)
    parser.add_argument("--cpu-only", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.profile, args.cpu_only), indent=2))
    except (DependencyError, metadata.PackageNotFoundError) as error:
        parser.exit(1, f"ASTRA dependency preflight failed: {error}\n")


if __name__ == "__main__":
    main()
