"""
Aplicação Flask.
"""

from flask import Flask
from config import configure_app
from config.email_config import configure_mail
from database import init_db
from routes import auth_bp, util_bp, municipios_bp, gestao_bp, ambulatorial_bp, capacitacao_bp, distribuicao_bp

# Criar instância da aplicação Flask
app = Flask(__name__)

# Configurar Flask (CORS, middlewares, handlers de erro)
app = configure_app(app)

# Configurar email (Flask-Mail)
try:
    configure_mail(app)
    print("Flask-Mail configurado com sucesso")
except Exception as e:
    print(f"Aviso: Não foi possível configurar Flask-Mail: {e}")
    print("Recuperação de senha por email pode não funcionar")

# Registrar blueprints de rotas
app.register_blueprint(auth_bp)
app.register_blueprint(util_bp)
app.register_blueprint(municipios_bp)
app.register_blueprint(gestao_bp)
app.register_blueprint(ambulatorial_bp)
app.register_blueprint(capacitacao_bp)
app.register_blueprint(distribuicao_bp)


if __name__ == '__main__':
    # Inicializar banco de dados na primeira execução
    init_db()
    
    # Executar servidor Flask
    app.run(debug=True, port=5000, host='0.0.0.0')
