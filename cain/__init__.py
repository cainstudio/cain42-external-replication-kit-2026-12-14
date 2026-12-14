"""
CAIN Trust Fabric - AI Infrastructure Validated Trust Runtime
============================================================
The canonical runtime trust and control infrastructure for autonomous systems.

1-Line Usage:
    import cain

    # Guard any agent tool or consequential action
    @cain.guard(resource="database:prod", intent="query", risk="LOW")
    def run_query(sql: str):
        ...

    # Wrap any LLM or Agent client
    client = cain.wrap(openai_client)

    # Audit any agent, MCP server, or endpoint for vulnerabilities
    report = cain.audit("http://localhost:8000")
"""

import sys
from pathlib import Path

# Automatically ensure platform-gateway and substrate are in sys.path
_gateway_dir = Path(__file__).resolve().parent.parent / "platform-gateway"
if _gateway_dir.exists():
    if str(_gateway_dir) in sys.path:
        sys.path.remove(str(_gateway_dir))
    sys.path.insert(0, str(_gateway_dir))

_substrate_dir = Path(__file__).resolve().parent / "substrate"
if _substrate_dir.exists() and str(_substrate_dir) not in sys.path:
    sys.path.append(str(_substrate_dir))

from cain.config import CAIN_VERSION, CAIN_KERNEL_VERSION
from cain_sdk.action_decision import ActionDecision
from cain.guard import (
    guard,
    guard_action,
    trust,
    NotAuthorized,
    CainActionBlockedException,
    CainApprovalRequiredException,
)
from cain.wrap import (
    wrap,
    guard_agent,
    CainClientWrapper,
    wrap_mcp,
    wrap_a2a,
)
from cain.universal_wrapper import (
    MCPSmartWrapper,
    A2AAgentWrapper,
    A2ADelegationFabric,
    TrajectoryPassportEnvelope,
    FrameworkAdapter,
)
from cain.cain_epistemic_swarm_defense import (
    CainEpistemicSwarmDefenseEngine,
    get_epistemic_swarm_engine,
    OWASPAgenticInvariantSuite,
    EpistemicBFTCluster,
    SwarmStateProposal,
    ASIVerdict,
)
from cain.cain_actuarial_notary import (
    CAINUnderwritingRatingEngine,
    AutonomousStatutoryNotary,
    StandaloneOfflineNotaryVerifier,
    UnderwritingRatingClass,
    UnderwritingScoreBreakdown,
    get_underwriting_engine,
    get_statutory_notary,
)
from cain.certificate_cache import (
    CertificateCache,
    CachedCertificate,
    get_certificate_cache,
)
from cain.audit import (
    audit,
    AdversarialAgentAuditor,
    AuditReport,
    ProbeResult,
)
from cain.mcp_proxy import (
    MCPTransparentInterceptor,
    MCPToolCallEvaluation,
    StdioMCPProxy,
    create_mcp_proxy_app,
)
from cain.opa import (
    eval_rego,
    OPATrustBridge,
    RegoEvaluationResult,
)
from cain.spiffe import (
    bind_spiffe,
    verify_spiffe_envelope,
    SecurityDenialError,
    SpiffeWorkloadBridge,
    SpiffeIdentity,
    SpiffeSecurityContextEnvelope,
)
from cain.telemetry import (
    format_siem_event,
    emit_siem_event,
    SIEMEventFormatter,
    SIEMDispatcher,
)
from cain.compliance import (
    EUAIActComplianceReporter,
    ISO42001ComplianceReporter,
    EUAIActComplianceReport,
    ISO42001AuditReport,
    generate_compliance_report,
)
from cain.worm_export import (
    WORMEvidenceExporter,
    WORMEvidencePackage,
    MerkleTree,
    verify_worm_package,
)
from cain.insurance import (
    ActuarialRiskEngine,
    AgentFleetRiskProfile,
    ActuarialUnderwritingCertificate,
    InsuranceDiscountTier,
)
from cain.quarantine import (
    SwarmFleetQuarantine,
    QuarantineRecord,
    QuarantineLevel,
    QuarantineStatus,
    get_quarantine_manager,
)
from cain.kernel import (
    CainTrustRuntimeKernel,
    TrustExecutionContext,
    ActionCapabilityToken,
    KernelDecision,
    KernelEnforcementStatus,
    KernelHealthStatus,
    FactLayer,
    get_kernel,
)
from cain.memory import (
    GovernedMemoryClient,
    GovernedMemoryItem,
    VectorSanitizer,
    VectorSanitizationReport,
    get_memory_client,
    store_memory,
    retrieve_memory,
    sanitize_vector,
)
from cain.passport import (
    TrajectoryPassportClient,
    InterEnterpriseSettlementReceipt,
    get_passport_client,
    issue_passport,
    verify_passport,
    settle_cross_enterprise,
)
from cain.enclave import (
    EnclaveClient,
    EnclaveAttestationReport,
    EnclaveType,
    get_enclave_client,
    attest_node_key,
    verify_hardware_quote,
)
from cain.sovereign import (
    SovereignDefenseClient,
    SovereignCertificationReport,
    LocalRootOfTrust,
    get_sovereign_client,
    certify_sovereign_environment,
    notarize_sovereign_action,
)
from cain.sdk import (
    CAINTrustRuntime,
    ActionAuthorizationError,
    ActionExecutionBreachError,
)
from cain.cain_kernel_enforcement import (
    CainKernelEnforcer,
    LibSeccompBinding,
    SandboxedExecutionResult,
)
from cain.universal_wrapper import (
    MCPSmartWrapper,
    A2ADelegationFabric,
    TrajectoryPassportEnvelope,
    FrameworkAdapter,
)
from cain.cain_epistemic_swarm_defense import (
    OWASPAgenticInvariantSuite,
    EpistemicBFTCluster,
    CainEpistemicSwarmDefenseEngine,
)
from cain.cain_actuarial_notary import (
    CAINUnderwritingRatingEngine,
    AutonomousStatutoryNotary,
    StandaloneOfflineNotaryVerifier,
)
from cain.cain_trifecta_monopoly import (
    NonHumanIdentityManager,
    NonHumanIdentityRecord,
    NHIStatus,
    IdentityRevocationReceipt,
    GuardedUtilityMeteringEngine,
    GuardedActionMeteringReceipt,
    TenantAccountBalance,
    ActionRiskTier,
    InsufficientCreditsException,
    HardwareEnclaveAttestationEngine,
    EnclaveVendor,
    EnclaveQuotePayload,
    EnclaveAttestationCertificate,
    TrifectaProofFederation,
    TrifectaFederationReport,
    CleanroomTrifectaVerifier,
)
try:
    from cain.frontier import (
        CAINFrontierSuite,
        get_frontier_suite,
    )
except ImportError as _frontier_exc:  # optional extra: pip install "cain-trust[frontier]" (numpy, z3-solver)
    _FRONTIER_MISSING = f"{type(_frontier_exc).__name__}: {_frontier_exc}"

    class CAINFrontierSuite:  # type: ignore[no-redef]
        def __init__(self, *a, **kw):
            raise ImportError("the CAIN Frontier suite needs the 'frontier' extra: "
                              "pip install 'cain-trust[frontier]' (" + _FRONTIER_MISSING + ")")

    def get_frontier_suite(*a, **kw):  # type: ignore[no-redef]
        return CAINFrontierSuite()

__version__ = CAIN_VERSION

__all__ = [
    "CAINTrustRuntime",
    "ActionAuthorizationError",
    "ActionExecutionBreachError",
    "guard",
    "guard_action",
    "trust",
    "NotAuthorized",
    "get_kernel",
    "get_memory_client",
    "get_passport_client",
    "get_enclave_client",
    "get_sovereign_client",
    "store_memory",
    "retrieve_memory",
    "sanitize_vector",
    "issue_passport",
    "verify_passport",
    "settle_cross_enterprise",
    "attest_node_key",
    "verify_hardware_quote",
    "certify_sovereign_environment",
    "notarize_sovereign_action",
    "GovernedMemoryClient",
    "GovernedMemoryItem",
    "VectorSanitizer",
    "VectorSanitizationReport",
    "TrajectoryPassportClient",
    "InterEnterpriseSettlementReceipt",
    "EnclaveClient",
    "EnclaveAttestationReport",
    "EnclaveType",
    "SovereignDefenseClient",
    "SovereignCertificationReport",
    "LocalRootOfTrust",
    "CainTrustRuntimeKernel",
    "TrustExecutionContext",
    "ActionCapabilityToken",
    "KernelDecision",
    "KernelEnforcementStatus",
    "KernelHealthStatus",
    "FactLayer",
    "wrap",
    "guard_agent",
    "audit",
    "ActionDecision",
    "CainActionBlockedException",
    "CainApprovalRequiredException",
    "CainClientWrapper",
    "CertificateCache",
    "CachedCertificate",
    "get_certificate_cache",
    "AdversarialAgentAuditor",
    "AuditReport",
    "ProbeResult",
    "MCPTransparentInterceptor",
    "MCPToolCallEvaluation",
    "StdioMCPProxy",
    "create_mcp_proxy_app",
    "eval_rego",
    "OPATrustBridge",
    "RegoEvaluationResult",
    "bind_spiffe",
    "verify_spiffe_envelope",
    "SecurityDenialError",
    "SpiffeWorkloadBridge",
    "SpiffeIdentity",
    "SpiffeSecurityContextEnvelope",
    "format_siem_event",
    "emit_siem_event",
    "SIEMEventFormatter",
    "SIEMDispatcher",
    "EUAIActComplianceReporter",
    "ISO42001ComplianceReporter",
    "EUAIActComplianceReport",
    "ISO42001AuditReport",
    "generate_compliance_report",
    "WORMEvidenceExporter",
    "WORMEvidencePackage",
    "MerkleTree",
    "verify_worm_package",
    "ActuarialRiskEngine",
    "AgentFleetRiskProfile",
    "ActuarialUnderwritingCertificate",
    "InsuranceDiscountTier",
    "SwarmFleetQuarantine",
    "QuarantineRecord",
    "QuarantineLevel",
    "QuarantineStatus",
    "get_quarantine_manager",
    "CainKernelEnforcer",
    "LibSeccompBinding",
    "SandboxedExecutionResult",
    "MCPSmartWrapper",
    "A2ADelegationFabric",
    "TrajectoryPassportEnvelope",
    "FrameworkAdapter",
    "OWASPAgenticInvariantSuite",
    "EpistemicBFTCluster",
    "CainEpistemicSwarmDefenseEngine",
    "CAINUnderwritingRatingEngine",
    "AutonomousStatutoryNotary",
    "StandaloneOfflineNotaryVerifier",
    "NonHumanIdentityManager",
    "NonHumanIdentityRecord",
    "NHIStatus",
    "IdentityRevocationReceipt",
    "GuardedUtilityMeteringEngine",
    "GuardedActionMeteringReceipt",
    "TenantAccountBalance",
    "ActionRiskTier",
    "InsufficientCreditsException",
    "HardwareEnclaveAttestationEngine",
    "EnclaveVendor",
    "EnclaveQuotePayload",
    "EnclaveAttestationCertificate",
    "TrifectaProofFederation",
    "TrifectaFederationReport",
    "CleanroomTrifectaVerifier",
    "CAINFrontierSuite",
    "get_frontier_suite",
    "__version__",
]
