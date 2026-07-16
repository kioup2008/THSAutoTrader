"""统一的HTTP JSON响应工具

集中构造 {"status": "success"/"error", ...} 结构，避免在各个接口中
重复拼装相同的响应字典。
"""

from flask import jsonify


def success_response(data=None, message=None, **extra):
    """构造成功响应

    Args:
        data: 业务数据，为None时不加入data字段
        message (str): 提示信息，为None时不加入message字段
        **extra: 需要附加到响应根节点的额外字段（如timestamp）
    Returns:
        flask.Response: jsonify后的响应对象
    """
    payload = {"status": "success"}
    if message is not None:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    payload.update(extra)
    return jsonify(payload)


def error_response(message, status_code=None):
    """构造错误响应

    Args:
        message (str): 错误信息
        status_code (int): HTTP状态码，为None时返回200（保持原有行为）
    Returns:
        flask.Response 或 (flask.Response, int)
    """
    response = jsonify({"status": "error", "message": message})
    if status_code is not None:
        return response, status_code
    return response
