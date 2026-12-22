from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    """Configuração do serviço de IA. Provedor e modelo são trocáveis por variável de ambiente (soberania)."""

    model_config = SettingsConfigDict(env_prefix="IA_", env_file=".env", extra="ignore")

    chave_interna: str = "trocar-em-producao"
    provedor: str = "nenhum"  # ex.: openai, anthropic, local
    modelo: str = ""
    versao: str = "dev"


config = Config()
