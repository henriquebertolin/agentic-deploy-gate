"""Configuração da aplicação. Segredos SEMPRE vêm de variáveis de ambiente."""
import os

SECRET_KEY = os.environ.get("APP_SECRET_KEY", "dev-only-not-a-secret")
TOKEN_TTL_SECONDS = int(os.environ.get("APP_TOKEN_TTL", "3600"))
MAX_ORDER_QUANTITY = 100
MAX_COUPON_DISCOUNT = 0.30  # 30% — limite definido em docs/spec.md
MIN_PASSWORD_LENGTH = 8
