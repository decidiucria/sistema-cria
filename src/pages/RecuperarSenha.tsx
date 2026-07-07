import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { Key, ArrowLeft, AlertCircle, CheckCircle, Mail } from 'lucide-react';

export default function RecuperarSenha() {
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [erro, setErro] = useState('');
  const [carregando, setCarregando] = useState(false);
  const [emailEnviado, setEmailEnviado] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');

    if (!email || !email.includes('@')) {
      setErro('Email válido é obrigatório');
      return;
    }

    try {
      setCarregando(true);
      const response = await fetch('/api/auth/forgot-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.toLowerCase() }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Erro ao solicitar recuperação de senha');
      }

      setEmailEnviado(true);
    } catch (error: any) {
      setErro(error.message || 'Erro ao solicitar recuperação de senha');
    } finally {
      setCarregando(false);
    }
  };

  if (emailEnviado) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
        <div className="max-w-md w-full">
          <div className="text-center mb-8">
            <div className="flex justify-center mb-4">
              <div className="w-16 h-16 bg-green-600 rounded-full flex items-center justify-center">
                <CheckCircle className="text-white" size={32} />
              </div>
            </div>
            <h1 className="text-2xl font-bold text-gray-800 mb-2">Solicitação Enviada!</h1>
            <p className="text-gray-600 text-sm">
              Se o email está cadastrado no sistema, você receberá um link para redefinir sua senha.
            </p>
          </div>

          <div className="bg-white rounded-lg shadow-sm p-6 space-y-4">
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <p className="text-sm font-medium text-blue-900 mb-2">O que fazer agora:</p>
              <ul className="text-sm text-blue-800 space-y-2">
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 font-bold">1.</span>
                  <span>Verifique seu email (inclusive spam)</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 font-bold">2.</span>
                  <span>Clique no link de redefinição de senha</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 font-bold">3.</span>
                  <span>Defina uma nova senha</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 font-bold">4.</span>
                  <span>Faça login com sua nova senha</span>
                </li>
              </ul>
            </div>

            <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
              <p className="text-sm font-medium text-yellow-900 mb-2">Importante:</p>
              <ul className="text-sm text-yellow-800 space-y-1">
                <li>O link expira em 1 hora</li>
                <li>O link é de uso único</li>
                <li>Nunca compartilhe este link com ninguém</li>
              </ul>
            </div>

            <div className="space-y-2">
              <button
                onClick={() => navigate('/login')}
                className="w-full px-4 py-3 bg-[#1a4d2e] text-white rounded-lg hover:bg-[#143d24] transition-colors font-medium"
              >
                Ir para Login
              </button>
              <button
                onClick={() => {
                  setEmailEnviado(false);
                  setEmail('');
                }}
                className="w-full px-4 py-3 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors"
              >
                Solicitar Outra Recuperação
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
      <div className="max-w-md w-full">
        <div className="text-center mb-8">
          <div className="flex justify-center mb-4">
            <div className="w-16 h-16 bg-[#1a4d2e] rounded-full flex items-center justify-center">
              <Mail className="text-white" size={32} />
            </div>
          </div>
          <h1 className="text-2xl font-bold text-gray-800 mb-2">Recuperar Senha</h1>
          <p className="text-gray-600 text-sm">
            Digite seu email cadastrado no sistema. Enviaremos um link para redefinir sua senha.
          </p>
        </div>

        <div className="bg-white rounded-lg shadow-sm p-6">
          {erro && (
            <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg flex items-start gap-2">
              <AlertCircle className="text-red-600 flex-shrink-0 mt-0.5" size={18} />
              <p className="text-sm text-red-800">{erro}</p>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Email <span className="text-red-500">*</span>
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-[#1a4d2e] focus:border-transparent"
                placeholder="seu.email@exemplo.com"
                required
              />
            </div>

            <button
              type="submit"
              disabled={carregando}
              className="w-full px-4 py-3 bg-[#1a4d2e] text-white rounded-lg hover:bg-[#143d24] transition-colors disabled:bg-gray-400 disabled:cursor-not-allowed font-medium"
            >
              {carregando ? 'Enviando...' : 'Enviar Link de Recuperação'}
            </button>
          </form>

          <div className="mt-6 pt-6 border-t border-gray-200">
            <Link
              to="/login"
              className="flex items-center justify-center gap-2 text-sm text-gray-600 hover:text-gray-800 transition-colors"
            >
              <ArrowLeft size={16} />
              Voltar para Login
            </Link>
          </div>
        </div>

        <div className="mt-6 bg-blue-50 border border-blue-200 rounded-lg p-4">
          <p className="text-sm text-blue-900 font-medium mb-2">Como funciona:</p>
          <ol className="text-sm text-blue-800 space-y-1 list-decimal list-inside">
            <li>Digite seu email cadastrado</li>
            <li>Você receberá um email com um link seguro</li>
            <li>O link expira em 1 hora</li>
            <li>Clique no link para redefinir sua senha</li>
            <li>Crie uma nova senha segura</li>
            <li>Faça login com sua nova senha</li>
          </ol>
        </div>
      </div>
    </div>
  );
}
