import { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { Lock, CheckCircle, AlertCircle, Eye, EyeOff } from 'lucide-react';

export default function ResetPassword() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token');

  const [nova_senha, setNovaSenha] = useState('');
  const [confirmar_senha, setConfirmarSenha] = useState('');
  const [mostrarSenha, setMostrarSenha] = useState(false);
  const [mostrarConfirmacao, setMostrarConfirmacao] = useState(false);
  const [carregando, setCarregando] = useState(false);
  const [validando, setValidando] = useState(true);
  const [tokenValido, setTokenValido] = useState(false);
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState(false);

  // Validar token ao carregar a página
  useEffect(() => {
    const validarToken = async () => {
      if (!token) {
        setErro('Token não fornecido');
        setValidando(false);
        return;
      }

      try {
        const response = await fetch(`/api/auth/reset-password/verify/${token}`);
        
        if (response.ok) {
          setTokenValido(true);
        } else {
          const data = await response.json();
          setErro(data.error || 'Token inválido ou expirado');
        }
      } catch (error) {
        setErro('Erro ao validar token');
        console.error(error);
      } finally {
        setValidando(false);
      }
    };

    validarToken();
  }, [token]);

  const validarForcaSenha = (senha: string) => {
    const requisitos = {
      tamanho: senha.length >= 8,
      maiuscula: /[A-Z]/.test(senha),
      minuscula: /[a-z]/.test(senha),
      numero: /[0-9]/.test(senha),
      especial: /[!@#$%^&*(),.?":{}|<>]/.test(senha),
    };
    return requisitos;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro('');

    if (!nova_senha || !confirmar_senha) {
      setErro('Todos os campos são obrigatórios');
      return;
    }

    if (nova_senha.length < 6) {
      setErro('Senha deve ter pelo menos 6 caracteres');
      return;
    }

    if (nova_senha !== confirmar_senha) {
      setErro('As senhas não são iguais');
      return;
    }

    try {
      setCarregando(true);
      const response = await fetch('/api/auth/reset-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          token,
          nova_senha,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Erro ao redefinir senha');
      }

      setSucesso(true);
    } catch (error: any) {
      setErro(error.message || 'Erro ao redefinir senha. Tente novamente.');
    } finally {
      setCarregando(false);
    }
  };

  const forcaSenha = validarForcaSenha(nova_senha);
  const totalRequisitos = Object.values(forcaSenha).filter(Boolean).length;
  const senhasIguais = nova_senha && confirmar_senha && nova_senha === confirmar_senha;

  // Carregando token
  if (validando) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
        <div className="max-w-md w-full">
          <div className="text-center">
            <div className="inline-block">
              <div className="animate-spin rounded-full h-12 w-12 border-4 border-gray-300 border-t-[#1a4d2e]"></div>
            </div>
            <p className="mt-4 text-gray-600">Validando token...</p>
          </div>
        </div>
      </div>
    );
  }

  // Token inválido ou expirado
  if (!tokenValido) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
        <div className="max-w-md w-full">
          <div className="text-center mb-8">
            <div className="flex justify-center mb-4">
              <div className="w-16 h-16 bg-red-600 rounded-full flex items-center justify-center">
                <AlertCircle className="text-white" size={32} />
              </div>
            </div>
            <h1 className="text-2xl font-bold text-gray-800 mb-2">Token Inválido ou Expirado</h1>
            <p className="text-gray-600 text-sm">{erro}</p>
          </div>

          <div className="bg-white rounded-lg shadow-sm p-6 space-y-4">
            <div className="bg-red-50 border border-red-200 rounded-lg p-4">
              <p className="text-sm text-red-900">
                O link de recuperação expirou ou é inválido. Solicite um novo link clicando em "Esqueci minha senha" na página de login.
              </p>
            </div>

            <button
              onClick={() => navigate('/recuperar-senha')}
              className="w-full px-4 py-3 bg-[#1a4d2e] text-white rounded-lg hover:bg-[#143d24] transition-colors font-medium"
            >
              Solicitar Novo Link
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Sucesso
  if (sucesso) {
    useEffect(() => {
      const timer = setTimeout(() => {
        navigate('/login');
      }, 3000);
      return () => clearTimeout(timer);
    }, [navigate]);

    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
        <div className="max-w-md w-full">
          <div className="text-center mb-8">
            <div className="flex justify-center mb-4">
              <div className="w-16 h-16 bg-green-600 rounded-full flex items-center justify-center">
                <CheckCircle className="text-white" size={32} />
              </div>
            </div>
            <h1 className="text-2xl font-bold text-gray-800 mb-2">Senha Redefinida!</h1>
            <p className="text-gray-600 text-sm">
              Sua senha foi alterada com sucesso. Você pode fazer login com sua nova senha.
            </p>
          </div>

          <div className="bg-white rounded-lg shadow-sm p-6 space-y-4">
            <div className="bg-green-50 border border-green-200 rounded-lg p-4">
              <p className="text-sm text-green-900">
                Você será redirecionado para a página de login em alguns segundos...
              </p>
            </div>

            <button
              onClick={() => navigate('/login')}
              className="w-full px-4 py-3 bg-[#1a4d2e] text-white rounded-lg hover:bg-[#143d24] transition-colors font-medium"
            >
              Ir para Login
            </button>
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
              <Lock className="text-white" size={32} />
            </div>
          </div>
          <h1 className="text-2xl font-bold text-gray-800 mb-2">Redefinir Senha</h1>
          <p className="text-gray-600 text-sm">
            Digite sua nova senha abaixo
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
            {/* Nova Senha */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Nova Senha <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <input
                  type={mostrarSenha ? 'text' : 'password'}
                  value={nova_senha}
                  onChange={(e) => setNovaSenha(e.target.value)}
                  className="w-full px-4 py-3 pr-12 border border-gray-300 rounded-lg focus:ring-2 focus:ring-[#1a4d2e] focus:border-transparent"
                  placeholder="Sua nova senha"
                  required
                />
                <button
                  type="button"
                  onClick={() => setMostrarSenha(!mostrarSenha)}
                  className="absolute right-3 top-3 text-gray-400 hover:text-gray-600"
                >
                  {mostrarSenha ? <EyeOff size={20} /> : <Eye size={20} />}
                </button>
              </div>

              {/* Indicador de Força da Senha */}
              {nova_senha && (
                <div className="mt-3 space-y-2">
                  <div className="flex justify-between items-center mb-1">
                    <span className="text-xs font-medium text-gray-600">Força da senha:</span>
                    <span className="text-xs font-bold text-gray-600">{totalRequisitos}/5</span>
                  </div>
                  <div className="w-full bg-gray-200 rounded-full h-2">
                    <div
                      className={`h-2 rounded-full transition-all ${
                        totalRequisitos <= 1
                          ? 'w-1/5 bg-red-500'
                          : totalRequisitos === 2
                          ? 'w-2/5 bg-orange-500'
                          : totalRequisitos === 3
                          ? 'w-3/5 bg-yellow-500'
                          : totalRequisitos === 4
                          ? 'w-4/5 bg-lime-500'
                          : 'w-full bg-green-500'
                      }`}
                    />
                  </div>

                  <div className="text-xs text-gray-600 space-y-1 mt-2">
                    <p className={forcaSenha.tamanho ? 'text-green-600' : ''}>
                      {forcaSenha.tamanho ? '✓' : '○'} Mínimo 8 caracteres
                    </p>
                    <p className={forcaSenha.maiuscula ? 'text-green-600' : ''}>
                      {forcaSenha.maiuscula ? '✓' : '○'} Letra maiúscula (A-Z)
                    </p>
                    <p className={forcaSenha.minuscula ? 'text-green-600' : ''}>
                      {forcaSenha.minuscula ? '✓' : '○'} Letra minúscula (a-z)
                    </p>
                    <p className={forcaSenha.numero ? 'text-green-600' : ''}>
                      {forcaSenha.numero ? '✓' : '○'} Número (0-9)
                    </p>
                    <p className={forcaSenha.especial ? 'text-green-600' : ''}>
                      {forcaSenha.especial ? '✓' : '○'} Caractere especial (!@#$%^&*)
                    </p>
                  </div>
                </div>
              )}
            </div>

            {/* Confirmar Senha */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Confirmar Senha <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <input
                  type={mostrarConfirmacao ? 'text' : 'password'}
                  value={confirmar_senha}
                  onChange={(e) => setConfirmarSenha(e.target.value)}
                  className="w-full px-4 py-3 pr-12 border border-gray-300 rounded-lg focus:ring-2 focus:ring-[#1a4d2e] focus:border-transparent"
                  placeholder="Confirme sua nova senha"
                  required
                />
                <button
                  type="button"
                  onClick={() => setMostrarConfirmacao(!mostrarConfirmacao)}
                  className="absolute right-3 top-3 text-gray-400 hover:text-gray-600"
                >
                  {mostrarConfirmacao ? <EyeOff size={20} /> : <Eye size={20} />}
                </button>
              </div>

              {confirmar_senha && (
                <p
                  className={`text-xs mt-2 ${
                    senhasIguais ? 'text-green-600' : 'text-red-600'
                  }`}
                >
                  {senhasIguais ? '✓ Senhas coincidem' : '✗ Senhas não coincidem'}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={carregando || !senhasIguais || nova_senha.length < 6}
              className="w-full px-4 py-3 bg-[#1a4d2e] text-white rounded-lg hover:bg-[#143d24] transition-colors disabled:bg-gray-400 disabled:cursor-not-allowed font-medium"
            >
              {carregando ? 'Redefinindo...' : 'Redefinir Senha'}
            </button>
          </form>
        </div>

        <div className="mt-6 bg-blue-50 border border-blue-200 rounded-lg p-4">
          <p className="text-sm text-blue-900 font-medium mb-2">Dicas de segurança:</p>
          <ul className="text-sm text-blue-800 space-y-1">
            <li>Use uma senha forte com letras, números e símbolos</li>
            <li>Não use informações pessoais (nome, CPF, telefone)</li>
            <li>Use uma senha diferente de outras contas</li>
            <li>Guarde sua senha em um local seguro</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
