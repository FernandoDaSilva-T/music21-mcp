#!/bin/bash

VENV_DIR=".venv"

# Se o venv não existir, cria
if [ ! -d "$VENV_DIR" ]; then
    echo "Venv não encontrado. Criando ambiente virtual..."
    python3.10 -m venv "$VENV_DIR"
fi

# Verifica se o ambiente virtual já está ativo
if [ -z "$VIRTUAL_ENV" ]; then
    # Ativa o ambiente virtual somente se não estiver ativo
    echo "Ativando ambiente virtual..."
    source "$VENV_DIR/bin/activate"
else
    echo "Ambiente virtual já está ativo: $VIRTUAL_ENV"
fi


# Confirma se o uv tá instalado no ambiente virtual
if ! "$VENV_DIR/bin/pip" show uv &> /dev/null; then
    echo "Instalando uv no ambiente virtual..."
    "$VENV_DIR/bin/pip" install uv
fi

# Sempre tenta instalar as dependências
echo "Instalando dependências com uv..."
if "$VENV_DIR/bin/uv" pip install -r requirements.txt; then
    echo "Dependências instaladas com sucesso."
    touch "$VENV_DIR/.installed" # Você pode remover esta linha se quiser reinstalar sempre
else
    echo "Erro ao instalar dependências com uv. Verifique o arquivo requirements.txt e possíveis erros."
fi

# Roda a aplicação usando o python do venv
echo "Executando a aplicação..."
"$VENV_DIR/bin/python" main.py

