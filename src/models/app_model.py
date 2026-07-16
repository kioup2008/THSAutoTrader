import json
import os
from ..common.operation_result import OperationResult  # 从common目录导入

class AppModel:
    def __init__(self):
        self._config = self._load_config()

    def get_target_app(self):
        return self._config.get('default_app_path')

    def set_target_app(self, path):
        self._config['default_app_path'] = path
        self._save_config()

    def get_trading_app(self):
        """获取下单程序路径，路径规则为：app_path同级目录下的xiadan.exe"""
        app_path = self.get_target_app()
        if app_path:
            return os.path.join(os.path.dirname(app_path), 'xiadan.exe')
        return None

    def _load_config(self):
        default_config = {
            'default_app_path': 'D:\\同花顺软件\\同花顺\\hexin.exe',
            'window_monitor': {
                'enabled': True,           # 是否启用窗口监控
                'check_interval': 5        # 检查间隔（秒）
            },
            'server': {
                # 默认仅监听本机回环地址，避免局域网内任何人都能调用下单接口。
                # 如需局域网访问，请显式改为 '0.0.0.0' 并务必配置 api_token。
                'host': '127.0.0.1',
                'port': 5000,
                'signaling_port': 8000,
                # 为空表示不启用鉴权；一旦设置，除 /health 外所有接口都需携带该令牌
                # （请求头 X-API-Token 或查询参数 token）。
                'api_token': '',
                # 允许跨域的来源；默认仅允许本机来源，防止任意网站借用浏览器发起下单请求。
                'allowed_origins': [
                    'http://localhost:5000',
                    'http://127.0.0.1:5000'
                ]
            }
        }
        try:
            with open('config/app_config.json') as f:
                loaded = json.load(f)
                # 合并默认配置，确保新增字段有默认值
                for key, value in default_config.items():
                    if key not in loaded:
                        loaded[key] = value
                    elif isinstance(value, dict):
                        for sub_key, sub_value in value.items():
                            if sub_key not in loaded[key]:
                                loaded[key][sub_key] = sub_value
                return loaded
        except FileNotFoundError:
            return default_config

    def _save_config(self):
        # 确保config目录存在
        os.makedirs('config', exist_ok=True)
        with open('config/app_config.json', 'w') as f:
            json.dump(self._config, f) 
    
    def get_cache_dir(self):
        # 获取当前脚本所在目录
        return "cache/"
    
    def get_tesseract_dir(self):
        """获取tesseract-ocr目录"""
        return "Tesseract-OCR/"

    def get_window_monitor_config(self):
        """获取窗口监控配置"""
        return self._config.get('window_monitor', {
            'enabled': True,
            'check_interval': 5
        })

    def get_server_config(self):
        """获取HTTP/信令服务的网络与鉴权配置"""
        return self._config.get('server', {
            'host': '127.0.0.1',
            'port': 5000,
            'signaling_port': 8000,
            'api_token': '',
            'allowed_origins': [
                'http://localhost:5000',
                'http://127.0.0.1:5000'
            ]
        })

    def set_window_monitor_enabled(self, enabled: bool):
        """设置窗口监控启用状态"""
        if 'window_monitor' not in self._config:
            self._config['window_monitor'] = {}
        self._config['window_monitor']['enabled'] = enabled
        self._save_config()
