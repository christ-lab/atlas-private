from __future__ import annotations

from atlas.core.single_instance import SingleInstanceLock


class FakeKernel:
    def __init__(self, existing=False):
        self.existing = existing
        self.closed = []
    def CreateMutexW(self, _security, _initial, _name):
        return 111
    def GetLastError(self):
        return 183 if self.existing else 0
    def CloseHandle(self, handle):
        self.closed.append(handle)
    def ReleaseMutex(self, _handle):
        pass


def test_mutex_acquire_and_release():
    kernel = FakeKernel()
    lock = SingleInstanceLock()
    assert lock.acquire(kernel32=kernel, summon=False)
    lock.release(kernel32=kernel)
    assert lock.owner is False


def test_duplicate_mutex_is_detected_and_handle_closed(monkeypatch):
    import atlas.core.single_instance as module
    kernel = FakeKernel(existing=True)
    lock = SingleInstanceLock()
    monkeypatch.setattr(module, "_send_summon_qt", lambda: True)
    assert not lock.acquire(kernel32=kernel)
    assert kernel.closed == [111, 111]


def test_summon_ipc_handoff(monkeypatch):
    import atlas.core.single_instance as module
    called = []
    monkeypatch.setattr(module, "_send_summon_qt", lambda *_args, **_kwargs: called.append("SUMMON") or True)
    class DuplicateKernel(FakeKernel):
        def __init__(self): super().__init__(True)
    assert not SingleInstanceLock().acquire(kernel32=DuplicateKernel())
    assert called == ["SUMMON"]
