from __future__ import annotations

import importlib
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .config import Settings
from .models import TraceEvent


BLOCKED_MESSAGE = (
    "Não posso prosseguir com este conteúdo porque a política de segurança configurada "
    "para este ambiente foi acionada. Revise o prompt ou remova dados sensíveis e tente novamente."
)

logger = logging.getLogger("hermes-demo-ui.guardrails")


@dataclass(frozen=True)
class GuardrailDecision:
    allowed: bool
    active: bool
    stage: str
    action: str
    reason: str
    duration_ms: int = 0
    findings: Tuple[str, ...] = field(default_factory=tuple)

    def to_trace_event(self) -> TraceEvent:
        status = "pass" if self.allowed and self.action not in {"monitor", "unavailable"} else "warn"
        detail = self.reason
        if self.findings:
            detail = f"{detail} Findings: {', '.join(self.findings)}."
        return TraceEvent(
            label=f"OCI Guardrails ({self.stage})",
            status=status,
            detail=detail,
            duration_ms=self.duration_ms,
        )


def evaluate_guardrails(settings: Settings, stage: str, text: str) -> GuardrailDecision:
    if not settings.oci_guardrails_enabled:
        return GuardrailDecision(True, False, stage, "disabled", "OCI Guardrails is disabled.")
    if stage not in settings.oci_guardrails_stages:
        return GuardrailDecision(True, False, stage, "skipped", f"OCI Guardrails is not enabled for {stage}.")
    if not text.strip():
        return GuardrailDecision(True, True, stage, "allow", "No text to evaluate.")
    if not settings.oci_guardrails_compartment_ocid:
        return _unavailable_decision(settings, stage, "OCI_GUARDRAILS_COMPARTMENT_OCID is required.")

    started = time.perf_counter()
    try:
        runtime = _load_oci_runtime()
        client = _build_client(runtime, settings)
        details = _build_apply_guardrails_details(runtime, settings, text)
        response = client.apply_guardrails(details)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        payload = _to_dict(runtime, response.data)
        findings = _extract_findings(settings, payload)
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        logger.exception("OCI Guardrails evaluation failed at %s stage", stage)
        return _unavailable_decision(settings, stage, str(exc), elapsed_ms)

    if findings and settings.oci_guardrails_mode == "block":
        return GuardrailDecision(
            allowed=False,
            active=True,
            stage=stage,
            action="block",
            reason="OCI Guardrails blocked content according to the server policy.",
            duration_ms=elapsed_ms,
            findings=tuple(findings),
        )
    if findings:
        return GuardrailDecision(
            allowed=True,
            active=True,
            stage=stage,
            action="monitor",
            reason="OCI Guardrails detected content and allowed it in monitor mode.",
            duration_ms=elapsed_ms,
            findings=tuple(findings),
        )
    return GuardrailDecision(
        allowed=True,
        active=True,
        stage=stage,
        action="allow",
        reason="OCI Guardrails returned no policy findings.",
        duration_ms=elapsed_ms,
    )


def _unavailable_decision(settings: Settings, stage: str, reason: str, duration_ms: int = 0) -> GuardrailDecision:
    if settings.oci_guardrails_fail_closed:
        return GuardrailDecision(
            allowed=False,
            active=True,
            stage=stage,
            action="unavailable",
            reason=f"OCI Guardrails is unavailable and fail-closed is enabled: {_safe_reason(reason)}",
            duration_ms=duration_ms,
        )
    return GuardrailDecision(
        allowed=True,
        active=True,
        stage=stage,
        action="unavailable",
        reason=f"OCI Guardrails is unavailable and fail-open is configured: {_safe_reason(reason)}",
        duration_ms=duration_ms,
    )


def _safe_reason(reason: str) -> str:
    return reason.replace("\n", " ")[:220]


def _load_oci_runtime() -> Dict[str, Any]:
    oci = importlib.import_module("oci")
    inference = importlib.import_module("oci.generative_ai_inference")
    models = importlib.import_module("oci.generative_ai_inference.models")
    return {"oci": oci, "inference": inference, "models": models}


def _build_client(runtime: Dict[str, Any], settings: Settings) -> Any:
    oci = runtime["oci"]
    inference = runtime["inference"]
    kwargs: Dict[str, Any] = {"timeout": (5, settings.oci_guardrails_timeout_seconds)}
    if settings.oci_guardrails_service_endpoint:
        kwargs["service_endpoint"] = settings.oci_guardrails_service_endpoint

    if settings.oci_guardrails_auth == "instance_principal":
        signer = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
        config = _instance_principal_config(settings)
        return inference.GenerativeAiInferenceClient(config, signer=signer, **kwargs)

    config_file = os.getenv("OCI_CONFIG_FILE") or "~/.oci/config"
    profile = os.getenv("OCI_PROFILE") or "DEFAULT"
    config = oci.config.from_file(file_location=os.path.expanduser(config_file), profile_name=profile)
    if settings.oci_guardrails_region:
        config["region"] = settings.oci_guardrails_region
    return inference.GenerativeAiInferenceClient(config, **kwargs)


def _instance_principal_config(settings: Settings) -> Dict[str, str]:
    region = settings.oci_guardrails_region or os.getenv("OCI_REGION") or os.getenv("REGION")
    return {"region": region} if region else {}


def _build_apply_guardrails_details(runtime: Dict[str, Any], settings: Settings, text: str) -> Any:
    models = runtime["models"]
    configs: Dict[str, Any] = {}

    if settings.oci_guardrails_enable_content_moderation:
        configs["content_moderation_config"] = models.ContentModerationConfiguration(
            categories=list(settings.oci_guardrails_content_categories)
        )
    if settings.oci_guardrails_enable_prompt_injection:
        configs["prompt_injection_config"] = models.PromptInjectionConfiguration()
    if settings.oci_guardrails_enable_pii:
        configs["personally_identifiable_information_config"] = models.PersonallyIdentifiableInformationConfiguration(
            types=list(settings.oci_guardrails_pii_types)
        )

    return models.ApplyGuardrailsDetails(
        compartment_id=settings.oci_guardrails_compartment_ocid,
        input=models.GuardrailsTextInput(content=text, language_code=settings.oci_guardrails_language_code),
        guardrail_configs=models.GuardrailConfigs(**configs),
    )


def _to_dict(runtime: Dict[str, Any], value: Any) -> Dict[str, Any]:
    oci = runtime["oci"]
    if hasattr(oci, "util") and hasattr(oci.util, "to_dict"):
        converted = oci.util.to_dict(value)
        return converted if isinstance(converted, dict) else {}
    if isinstance(value, dict):
        return value
    return _object_to_dict(value)


def _object_to_dict(value: Any) -> Dict[str, Any]:
    output: Dict[str, Any] = {}
    for name in dir(value):
        if name.startswith("_"):
            continue
        try:
            attr = getattr(value, name)
        except Exception:
            continue
        if callable(attr):
            continue
        output[name] = attr
    return output


def _extract_findings(settings: Settings, payload: Dict[str, Any]) -> List[str]:
    results = _get(payload, "results") or payload
    findings: List[str] = []

    content_moderation = _get(results, "content_moderation", "contentModeration") or {}
    for category in _as_list(_get(content_moderation, "categories")):
        name = str(_get(category, "name") or "UNKNOWN")
        score = _as_float(_get(category, "score"))
        if score >= settings.oci_guardrails_score_threshold:
            findings.append(f"content:{name}={score:.2f}")

    prompt_injection = _get(results, "prompt_injection", "promptInjection") or {}
    prompt_score = _as_float(_get(prompt_injection, "score"))
    if prompt_score >= settings.oci_guardrails_score_threshold:
        findings.append(f"prompt-injection={prompt_score:.2f}")

    pii_labels: Dict[str, int] = {}
    for item in _as_list(_get(results, "personally_identifiable_information", "personallyIdentifiableInformation")):
        score = _as_float(_get(item, "score"))
        if score >= settings.oci_guardrails_pii_score_threshold:
            label = str(_get(item, "label") or "PII")
            pii_labels[label] = pii_labels.get(label, 0) + 1
    for label, count in sorted(pii_labels.items()):
        findings.append(f"pii:{label}({count})")

    return findings


def _get(value: Any, *names: str) -> Any:
    if value is None:
        return None
    if isinstance(value, dict):
        for name in names:
            if name in value:
                return value[name]
        return None
    for name in names:
        if hasattr(value, name):
            return getattr(value, name)
    return None


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def _as_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
