import os

class Config:
    """Configurações base que não mudam"""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'vlad-expert-chave-secreta'
    DATA_FOLDER = os.path.join(os.path.dirname(__file__), 'data')

class DevelopmentConfig(Config):
    """Configurações para você usar enquanto programa"""
    DEBUG = True
    TESTING = True

class ProductionConfig(Config):
    """Configurações para quando o site estiver online para todos"""
    DEBUG = False
    TESTING = False
    # Aqui você poderia adicionar configurações de banco de dados reais