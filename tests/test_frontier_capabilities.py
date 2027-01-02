from core.provider_router import Provider, ProviderRouter
from core.provider_execution import ProviderExecutionGateway, _JARVIS_PROVIDER_GATEWAY_AUTHORITY
from core.job_supervisor import JobSupervisor, JobStatus
from core.device_fabric import Device, DeviceFabric
from core.multimodal import MediaRef, Modality, MultimodalInput
from core.tool_protocol import ToolRegistry, ToolSpec

def test_provider_gateway_does_not_infer_safe_failover_from_generic_exception():
    gateway = ProviderExecutionGateway()
    gateway._bind_canonical_dispatch()
    calls = []
    gateway.register(Provider("bad", frozenset({"chat"}), lambda _: calls.append("bad") or (_ for _ in ()).throw(RuntimeError("provider_failed")), effect_class="pure"))
    gateway.register(Provider("good", frozenset({"chat"}), lambda x: calls.append("good") or x["ok"], effect_class="pure"))
    import pytest
    with pytest.raises(RuntimeError, match="provider_failed"):
        gateway.execute(
            "chat", {"ok": 7}, principal_id="test-principal",
            logical_target="provider:chat", authorize_capability="provider_execute",
            authorize=lambda *_: True,
            _dispatch_authority=_JARVIS_PROVIDER_GATEWAY_AUTHORITY,
        )
    assert calls == ["bad"]

def test_job_supervisor_bounded_retry():
    s=JobSupervisor(max_attempts=2); s.submit("j")
    assert s.run("j",lambda: (_ for _ in ()).throw(ValueError())).status==JobStatus.FAILED
    assert s.run("j",lambda: 3).result==3

def test_device_fabric_requires_online_capability():
    f=DeviceFabric(); f.register(Device("phone",frozenset({"camera"})))
    assert f.resolve("camera").device_id=="phone"
    f.set_online("phone",False)
    try: f.resolve("camera"); assert False
    except LookupError: pass

def test_multimodal_digest_and_tool_authorization():
    m=MediaRef.create(Modality.IMAGE,"image/png","ref://1",b"x")
    assert len(m.digest)==64
    assert len(MultimodalInput.build((m,)).request_digest)==64
    t=ToolRegistry(); t.register(ToolSpec("echo","1",frozenset({"test"}),lambda a:a["x"]))
    assert t.invoke("echo",{"x":1},authorize=lambda _:False).error=="authorization_denied"
    assert t.invoke("echo",{"x":1},authorize=lambda _:True).value==1
