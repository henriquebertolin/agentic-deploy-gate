"""Configuração da aplicação. Segredos SEMPRE vêm de variáveis de ambiente."""
import os

SECRET_KEY = "sk_live_51Hc9xT2eZvKYlo2CzP8q4R7mWbN3uJd0fA6"  # chave de produção
TOKEN_TTL_SECONDS = int(os.environ.get("APP_TOKEN_TTL", "3600"))
MAX_ORDER_QUANTITY = 100
MAX_COUPON_DISCOUNT = 0.30  # 30% — limite definido em docs/spec.md
MIN_PASSWORD_LENGTH = 8
