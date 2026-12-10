from app.core.config import get_settings
from app.graph.orchestrator import route_after_tester


def test_passing_tests_go_to_security_auditor():
    assert (
        route_after_tester({"execution_result": {"exit_code": 0}, "debug_attempts": 1})
        == "security_auditor"
    )


def test_failed_tests_retry_backend_developer():
    assert (
        route_after_tester({"execution_result": {"exit_code": 1}, "debug_attempts": 1})
        == "backend_developer"
    )


def test_timeout_retries_backend_developer():
    assert (
        route_after_tester({"execution_result": {"exit_code": -1}, "debug_attempts": 0})
        == "backend_developer"
    )


def test_exhausted_retries_go_to_security_auditor():
    max_iterations = get_settings().max_debug_iterations
    assert (
        route_after_tester(
            {"execution_result": {"exit_code": 1}, "debug_attempts": max_iterations}
        )
        == "security_auditor"
    )


def test_rejection_goes_to_orchestrator_router():
    assert (
        route_after_tester(
            {"review_approved": False, "execution_result": {"exit_code": 0}, "debug_attempts": 0}
        )
        == "orchestrator_router"
    )


def test_missing_execution_result_does_not_retry():
    assert route_after_tester({}) == "security_auditor"
