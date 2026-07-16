from src.common.operation_result import OperationResult


def test_defaults():
    result = OperationResult(success=True)
    assert result.success is True
    assert result.error is None
    assert result.data is None


def test_with_error():
    result = OperationResult(success=False, error="boom")
    assert result.success is False
    assert result.error == "boom"
    assert result.data is None


def test_with_data():
    payload = {"a": 1}
    result = OperationResult(success=True, data=payload)
    assert result.data is payload


def test_equality():
    assert OperationResult(True, None, None) == OperationResult(success=True)
    assert OperationResult(True, "e") != OperationResult(True, "x")
