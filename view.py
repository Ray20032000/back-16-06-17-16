import os  # Importa funções para mexer com arquivos e pastas do computador.
import threading  # Permite executar tarefas em paralelo (no código é usado para enviar email)
import random  # cria numros aleatórios (usado para codigo de recuperação e ativação)
from datetime import datetime, timedelta, timezone  # Trabalha com datas e horários.
import jwt  # Biblioteca usada para criar tokens de login. (os famosos crachás)
from flask import jsonify, request, make_response
# flask é a ferramenta que ajuda programadores a criarem sites, APIs e sistemas online de
# maneira rápida e simples
# jsonify é o que formata opython para outras linguas
from main import app, get_db_connection  # importa da main o app para rotas e o get_db_connection que
# cria conexão com o banco de dados
from funcao import (verificar_senha, criptografar, checar_senha,
                    enviando_email, gerar_token, verificar_reuso_senha, gerar_codigo, validar_complexidade_senha)


# importa da funcao, as funções


# verifica o "crachá" do usuario (token)
def verificar_token():
    print("HEADER TOKEN:", request.headers.get('token'))

    token = request.headers.get('token')

    if not token:
        return None

    try:
        usuario = jwt.decode(
            token,
            app.config['SECRET_KEY'],
            algorithms=['HS256']
        )

        print("USUARIO:", usuario)
        return usuario

    except Exception as e:
        print("ERRO JWT:", e)
        return None
# Monta o caminho da pasta onde as fotos de perfil serão salvas.
# Resultado:
# uploads/usuarios
# O os.path.join junta os nomes das pastas de forma correta para qualquer sistema operacional.
UPLOAD_PERFIL = os.path.join('uploads', 'usuarios')
SALAS = {
    'sala1': 'Sala 01',
    'sala2': 'Sala 02',
    'sala3': 'Sala 03',
    'sala4': 'Sala 04',
    'sala5': 'Sala 05',
    'sala6': 'Sala 06',
    'sala7': 'Sala 07',
    'sala8': 'Sala 08',
    'sala9': 'Sala 09',
    'sala10': 'Sala 10',
    'laboratorioinformatica1': 'Laboratorio de Informática 1',
    'laboratorioinformatica2': 'Laboratorio de Informática 2',
}
if not os.path.exists(UPLOAD_PERFIL):
    os.makedirs(UPLOAD_PERFIL)


# As rotas em Flask são definidas usando o decorador @app.route(), onde app é a instância
# da aplicação Flask. Este decorador permite associar uma função Python a uma URL específica.


@app.route('/criar_usuario', methods=['POST'])  # cria a rota /criar_usuario com metodo post
def criar_usuario():  # função criar_usuario é criada
    con = get_db_connection()  # conecta com banco
    if con is None:  # se não conectar, dá erro
        return jsonify({'erro': 'Erro ao conectar ao banco de dados'}), 500

    cur = con.cursor()  # busca no banco
    try:  # tratamento de erro
        dados = request.get_json(silent=True) or request.form  # pega os dados enviados pelo usuario

        nome = dados.get('nome')  # pega nome digitado pelo usuario
        email = dados.get('email')  # pega email
        senha = dados.get('senha')  # pega senha
        telefone = dados.get('telefone')  # pega telefone

        id_cargo = request.form.get('id_cargo')  # pega o id
        if not id_cargo:  # se nn foi mandado um id do cargo, ele é definido como 1 (professor)
            id_cargo = 1

        if not nome or nome.strip() == "":  # se nn for mandado um nome pelo usuario, o sistema exige que
            # o usuario de um nome
            return jsonify({'erro': 'Nome é obrigatório.'}), 400

        if not email or not senha:  # se não receber o email ou senha, exige email e senha
            return jsonify({'erro': 'Email e Senha são obrigatórios.'}), 400

        erro_senha = verificar_senha(senha)  # Chama da funcao.py a função verificar_senha
        if erro_senha:  # se der erro
            return jsonify({'erro': erro_senha}), 400  # retorna/mostra o erro

        cur.execute("SELECT id_usuario FROM usuario WHERE email = ?", (email,))
        # busca no banco se o email já foi registrado
        if cur.fetchone():  # se sim, mostra a mensagem de email já cadastrado
            return jsonify({'erro': 'E-mail já cadastrado.'}), 409

        senha_hash = criptografar(senha)  # criptografa a senha
        codigo_confirmacao = str(random.randint(100000, 999999))  # gera um número aleatório entre
        # 100000 e 999999 (6 dígitos) depois transforma em texto (string) para poder salvar/enviar
        # por e-mail

        # Cria um novo usuário na tabela usuario com os dados enviados pelo usuario
        cur.execute(""" 

            INSERT INTO usuario (
                nome, email, telefone, senha, id_cargo,
                conta_confirmada, bloqueado, tentativas_login
            ) VALUES (?, ?, ?, ?, ?, 0, 0, 0)
            RETURNING id_usuario
        """, (nome, email, telefone, senha_hash, id_cargo))

        id_usuario = cur.fetchone()[0]  # pega o id do usuario criado

        # salva um código de ativação (ex: 483920), id do usuario, e quantas vezes foi utilizado
        cur.execute("""
            INSERT INTO confirmar_codigo (id_usuario, codigo, utilizado)
            VALUES (?, ?, 0)
        """, (id_usuario, codigo_confirmacao))

        foto = request.files.get('foto')  ## Pega o arquivo enviado no formulário com o nome "foto"
        if foto:  # se tiver foto, ele salva
            foto.save(os.path.join(UPLOAD_PERFIL, f"perfil_{id_usuario}.jpg"))

        con.commit()

        # base do email
        assunto = "Ativação de Conta"
        corpo = f"Olá {nome}, seu código de ativação é: {codigo_confirmacao} :)"

        # envia código para o email do usuario
        threading.Thread(target=enviando_email, args=(email, assunto, corpo)).start()

        # envia o aviso no site pro usuario dizendo que o usuario foi criado e pra ver o email pra ativar
        # a conta
        return jsonify({
            "mensagem": "Usuário criado! Verifique seu e-mail.",
            "id_usuario": id_usuario,
        }), 201

    # se o usuario nn for criado, retorna o erro
    except Exception as e:
        if con: con.rollback()
        return jsonify({'erro': str(e)}), 500
    finally:
        if con: con.close()  # fecha


@app.route('/criar_admin', methods=['POST'])  # cria rota criar_admin com metodo post
def criar_admin():  # função criar_admin
    usuario = verificar_token()  # verifica token (crachá)
    if not usuario:  # se n achar o usuario
        return jsonify({'erro': 'Não autorizado'}), 401  # dá não autorizado
    if usuario['tipo'] != 'ADMIN':  # se NÃO for do tipo admin
        return jsonify({'erro': 'Apenas administradores podem criar outros admins'}), 403
        # erro, apenas admins podem criar outros admins

    con = get_db_connection()  # conecta com banco
    cur = con.cursor()  # busca no banco
    try:  # tenta
        dados = request.get_json(silent=True) or request.form  # pegar os dados digitados pelo admin

        nome = dados.get('nome')  # nome
        email = dados.get('email')  # email
        senha = dados.get('senha')  # senha
        telefone = dados.get('telefone')  # telefone

        if not nome or nome.strip() == "":  # se n tiver nome
            return jsonify({'erro': 'Nome é obrigatório.'}), 400  # nome obrigatório
        if not email or not senha:  # se não tiver email ou senha
            return jsonify({'erro': 'Email e Senha são obrigatórios.'}), 400  # email e senha obrigatórios

        erro_senha = verificar_senha(senha)  # verifica senha
        if erro_senha:  # se der erro ao verificar a senha
            return jsonify({'erro': erro_senha}), 400  # mostra erro de senha

        cur.execute("SELECT id_usuario FROM usuario WHERE email = ?", (email,))
        # Procura no banco de dados o usuário que tem esse email
        # O "?" é um espaço seguro onde o valor do email é colocado depois
        # Isso evita SQL Injection (ataque no banco)
        if cur.fetchone():  # se achar, email já cadastrado
            return jsonify({'erro': 'E-mail já cadastrado.'}), 409

        senha_hash = criptografar(senha)  # criptografa senha
        codigo_confirmacao = str(random.randint(100000, 999999))  # cria o codigo de confirmação

        # salva no banco de dados o que o admin escreveu no input
        cur.execute("""
            INSERT INTO usuario (
                nome, email, telefone, senha, id_cargo,
                conta_confirmada, bloqueado, tentativas_login
            ) VALUES (?, ?, ?, ?, 2, 0, 0, 0)
            RETURNING id_usuario
        """, (nome, email, telefone, senha_hash))

        id_usuario = cur.fetchone()[0]  # busca o id do usuario

        # salva o codigo de confirmação, id do usuario e quantas vezes foi utilizado
        cur.execute(""" 
            INSERT INTO confirmar_codigo (id_usuario, codigo, utilizado)
            VALUES (?, ?, 0)
        """, (id_usuario, codigo_confirmacao))

        foto = request.files.get('foto')  # define oq é a foto
        if foto:  # se exite "foto"
            foto.save(os.path.join(UPLOAD_PERFIL, f"perfil_{id_usuario}.jpg"))  # salva na pastinha do python

        con.commit()  # comita

        # email com o código de ativação/verificação
        threading.Thread(
            target=enviando_email,
            args=(email, "Ativação de Conta Admin",
                  f"Olá {nome}, e seja bem vindo. Seu código de ativação é: {codigo_confirmacao}")
        ).start()

        # retorna a mensagem admin criado
        return jsonify({
            "mensagem": "Admin criado! Verifique o e-mail para ativar a conta.",
            "id_usuario": id_usuario,
        }), 201

    except Exception as e:  # se acontecer algum erro, desfaz as alterações e mostra o erro
        if con: con.rollback()
        return jsonify({'erro': str(e)}), 500
    finally:
        if con: con.close()


@app.route('/confirmar_codigo', methods=['POST'])  # cria rota confirmar_codigo
def confirmar_codigo():  # cria função confirmar_codigo
    con = get_db_connection()  # conecta com banco
    cur = con.cursor()  # busca no banco
    try:  # tenta
        dados = request.get_json(silent=True) or request.form  # pega dados que o usuario digitou

        id_user = dados.get('id_usuario')  # pega o id do usuario
        cod = dados.get('codigo')  # pega o código salvo no banco

        if not id_user or not cod or str(cod).strip() == "":  # se o usuario mandar o dado vazio
            return jsonify({"erro": "ID do usuário e Código são obrigatórios e não podem estar vazios!"}), 400
        # pede o código

        id_user = int(id_user)  # transforma o ID recebido em número inteiro

        # procura no banco um código de confirmação válido
        cur.execute("""
            SELECT id_confirmacao
            FROM confirmar_codigo
            WHERE id_usuario = ? AND codigo = ? AND utilizado = 0
        """, (id_user, str(cod)))

        # pega o resultado da consulta
        resultado = cur.fetchone()

        # se não encontrou um código válido, retorna erro
        if not resultado:
            return jsonify({"erro": "Código inválido, já utilizado ou expirado."}), 400

        # se der certo, marca a conta do usuário como confirmada no banco
        cur.execute("UPDATE usuario SET conta_confirmada = 1 WHERE id_usuario = ?", (id_user,))

        # marca o código como utilizado para impedir reutilização
        cur.execute("UPDATE confirmar_codigo SET utilizado = 1 WHERE id_usuario = ? AND codigo = ?",
                    (id_user, str(cod)))

        con.commit()  # fecha banco
        return jsonify({"mensagem": "Conta ativada com sucesso! Pode logar agora."}), 200
        # mensagem de sucesso

    # se der erro
    except ValueError:
        return jsonify({"erro": "ID do usuário deve ser um número válido."}), 400  # mostra erro de id
    except Exception as e:
        return jsonify({"erro": f"Erro interno: {str(e)}"}), 500  # mostra erro interno
    finally:
        con.close()  # fecha


@app.route('/login_usuario', methods=['POST'])
def login_usuario():
    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:
        # recebe email e senha enviados pelo front-end
        dados = request.get_json(silent=True) or request.form
        email = dados.get('email')
        senha = dados.get('senha')

        # verifica se os campos foram preenchidos
        if not email or not senha:
            return jsonify({'erro': 'E-mail e senha são obrigatórios'}), 400

        # procura o usuário pelo email
        cur.execute("""
            SELECT u.id_usuario, u.senha, u.nome, c.nome, u.conta_confirmada,
                   u.bloqueado, u.tentativas_login, u.email, u.telefone
            FROM usuario u
            LEFT JOIN cargo c ON u.id_cargo = c.id_cargo
            WHERE u.email = ?
        """, (email,))

        res = cur.fetchone()

        # pega os dados retornados do banco
        id_user, hash_db, nome, cargo_nome, conf, bloq, tent, email_db, telefone = res

        # verifica se o usuário existe
        if not res:
            return jsonify({'erro': 'E-mail ou senha incorretos'}), 401

        id_user, hash_db, nome, cargo_nome, conf, bloq, tent, email_db, telefone = res

        # verifica se a conta está bloqueada
        if bloq == 1:
            return jsonify({'erro': 'Conta bloqueada por excesso de tentativas.'}), 403

        # se nn tiver confirmação, retorna mensagem de email nn confirmado
        if conf == 0:
            return jsonify({'erro': 'E-mail não confirmado.'}), 403

        if checar_senha(senha, hash_db):  # checa a senha

            # zera as tentativas de login
            cur.execute("UPDATE usuario SET tentativas_login = 0 WHERE id_usuario = ?", (id_user,))
            con.commit()

            # cria os dados do token de autenticação
            token_data = {
                'id': id_user,
                'tipo': (cargo_nome or 'USUARIO').upper(),
                'exp': datetime.now(timezone.utc) + timedelta(hours=2)
            }

            token = jwt.encode(token_data, app.config['SECRET_KEY'], algorithm='HS256')  # gera o token JWT

            # retorna os dados do usuário e o token
            return jsonify({
                'usuario': {
                    'id_usuario': id_user,
                    'nome': nome,
                    'email': email_db,
                    'telefone': telefone,
                    'tipo': (cargo_nome or 'USUARIO').upper()
                },
                'token': token
            }), 200

        else:  # verifica se o usuário é administrador
            eh_admin = (cargo_nome or '').upper() == 'ADMIN'
            novas_tentativas = tent + 1  # soma mais uma tentativa de login
            deve_bloquear = 1 if (novas_tentativas >= 3 and not eh_admin) else 0
            # bloqueia após 3 tentativas (exceto admin)

            # atualiza no banco a quantidade de tentativas e o status de bloqueio
            cur.execute("""
                UPDATE usuario
                SET tentativas_login = ?, bloqueado = ?
                WHERE id_usuario = ?
            """, (novas_tentativas, deve_bloquear, id_user))

            # salva as alterações no banco
            con.commit()

            # se atingiu o limite de tentativas, bloqueia a conta
            if deve_bloquear:
                return jsonify({'erro': 'Conta bloqueada após 3 tentativas.'}), 403

            # informa que a senha está errada e mostra a tentativa atual
            return jsonify({'erro': f'Senha incorreta. Tentativa {novas_tentativas}/3'}), 401

    except Exception as e:
        # retorna erro caso aconteça algum problema no servidor
        return jsonify({'erro': f'Erro interno: {str(e)}'}), 500

    finally:  # fecha a conexão com o banco de dados
        con.close()


# ==========================================
# LOGOUT
# ==========================================

# encerra a sessão do usuário
@app.route('/logout', methods=['POST'])
def logout():
    # retorna mensagem de logout realizado
    return jsonify({'mensagem': 'Logout realizado'}), 200


# ==========================================
# LISTAR USUÁRIOS
# ==========================================

# mostra todos os usuários cadastrados
@app.route('/usuarios', methods=['GET'])
def listar_usuarios():
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem login
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # apenas administradores podem acessar
    if usuario['tipo'] != 'ADMIN':
        return jsonify({'erro': 'Apenas administradores'}), 403

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # busca os dados dos usuários e seus cargos
        cur.execute("""
            SELECT u.id_usuario, u.nome, u.email, u.bloqueado, c.nome
            FROM usuario u
            LEFT JOIN cargo c ON u.id_cargo = c.id_cargo
        """)

        # pega todos os usuários encontrados
        usuarios = cur.fetchall()

        # organiza os dados em formato JSON
        resultado = [
            {
                'id_usuario': u[0],
                'nome': u[1],
                'email': u[2],
                'bloqueado': bool(u[3]),
                'cargo': u[4] or 'PROFESSOR'
            }
            for u in usuarios
        ]

        # retorna a lista de usuários
        return jsonify(resultado), 200

    except Exception as e:

        # retorna erro caso aconteça algum problema
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# EDITAR USUÁRIO
# ==========================================

# atualiza nome, senha e foto do usuário
@app.route('/editar_usuario/<int:id_usuario>', methods=['PUT', 'POST'])
def editar_usuario(id_usuario):
    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # busca os dados atuais do usuário
        cur.execute("SELECT senha, nome FROM usuario WHERE id_usuario = ?", (id_usuario,))
        res = cur.fetchone()

        # verifica se o usuário existe
        if not res:
            return jsonify({'erro': 'Usuário não encontrado'}), 404

        # guarda a senha e o nome atuais
        hash_atual, nome_atual = res

        # recebe os dados enviados pelo front-end
        dados = request.get_json(silent=True) or request.form

        # pega os novos dados
        nome_novo = dados.get('nome', '').strip()
        senha_nova = dados.get('senha', '').strip()
        foto = request.files.get('foto')

        # verifica se o nome foi informado
        if not nome_novo:
            return jsonify({'erro': 'O nome é obrigatório e não pode conter apenas espaços.'}), 400

        # verifica se foi enviada uma nova senha
        if senha_nova:

            # valida se a senha é forte
            if not validar_complexidade_senha(senha_nova):
                return jsonify({'erro': 'Senha muito fraca! Use 8+ caracteres, com letras e números.'}), 400

            # impede reutilizar senhas antigas
            if verificar_reuso_senha(id_usuario, senha_nova, cur):
                return jsonify({'erro': 'Você já usou esta senha antes.'}), 400

            # salva a senha antiga no histórico
            cur.execute(
                "INSERT INTO historico_senhas (id_usuario, senha_antiga) VALUES (?, ?)",
                (id_usuario, hash_atual)
            )

            # criptografa a nova senha
            hash_atual = criptografar(senha_nova)

        # atualiza nome e senha no banco
        cur.execute("""
            UPDATE usuario
            SET nome = ?, senha = ?
            WHERE id_usuario = ?
        """, (nome_novo, hash_atual, id_usuario))

        # salva a nova foto de perfil
        if foto:
            caminho_foto = os.path.join(UPLOAD_PERFIL, f"perfil_{id_usuario}.jpg")
            foto.save(caminho_foto)

        # salva as alterações
        con.commit()

        # retorna sucesso
        return jsonify({'mensagem': 'Perfil atualizado com sucesso!'}), 200

    except Exception as e:

        # retorna erro caso aconteça algum problema
        return jsonify({'erro': f'Erro interno: {str(e)}'}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# EXCLUIR USUÁRIO
# ==========================================

# remove um usuário do sistema
@app.route('/excluir_usuario/<int:id_usuario>', methods=['DELETE'])
def excluir_usuario(id_usuario):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # apenas administradores podem excluir usuários
    if usuario['tipo'] != 'ADMIN':
        return jsonify({'erro': 'Apenas administradores'}), 403

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # remove os códigos de confirmação vinculados ao usuário
        cur.execute(
            "DELETE FROM CONFIRMAR_CODIGO WHERE ID_USUARIO = ?",
            (id_usuario,)
        )

        # remove o usuário do banco de dados
        cur.execute(
            "DELETE FROM usuario WHERE id_usuario = ?",
            (id_usuario,)
        )

        # monta o caminho da foto de perfil
        caminho_foto = os.path.join(
            UPLOAD_PERFIL,
            f"perfil_{id_usuario}.jpg"
        )

        # remove a foto se ela existir
        if os.path.exists(caminho_foto):
            os.remove(caminho_foto)

        # salva as alterações
        con.commit()

        # retorna mensagem de sucesso
        return jsonify({
            'mensagem': 'Usuário e dados vinculados excluídos!'
        }), 200

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# BUSCAR USUÁRIO PELO NOME
# ==========================================

# procura usuários pelo nome
@app.route('/admin/buscar_nome', methods=['GET'])
def buscar_usuario():
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # apenas administradores podem pesquisar usuários
    if usuario['tipo'] != 'ADMIN':
        return jsonify({'erro': 'Apenas administradores'}), 403

    # recebe o nome digitado na pesquisa
    nome = request.args.get('nome', '')

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # busca usuários que contenham o nome informado
        cur.execute("""
            SELECT u.id_usuario, u.nome, u.email, u.bloqueado, c.nome
            FROM usuario u
            LEFT JOIN cargo c ON u.id_cargo = c.id_cargo
            WHERE UPPER(u.nome) LIKE UPPER(?)
        """, (f'%{nome}%',))

        # retorna os usuários encontrados
        return jsonify([
            {
                'id_usuario': u[0],
                'nome': u[1],
                'email': u[2],
                'bloqueado': bool(u[3]),
                'cargo': u[4] or 'PROFESSOR'
            }
            for u in cur.fetchall()
        ]), 200

    except Exception as e:

        # retorna erro caso aconteça algum problema
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# BLOQUEAR USUÁRIO
# ==========================================

# bloqueia um usuário para impedir novos logins
@app.route('/admin/bloquear/<int:id_usuario>', methods=['POST'])
def bloquear_usuario(id_usuario):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # apenas administradores podem bloquear usuários
    if usuario['tipo'] != 'ADMIN':
        return jsonify({'erro': 'Apenas administradores'}), 403

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # verifica se o usuário existe e qual é seu cargo
        cur.execute("""
            SELECT c.nome
            FROM usuario u
            LEFT JOIN cargo c ON u.id_cargo = c.id_cargo
            WHERE u.id_usuario = ?
        """, (id_usuario,))

        alvo = cur.fetchone()

        # verifica se encontrou o usuário
        if not alvo:
            return jsonify({'erro': 'Usuário não encontrado'}), 404

        # impede que um administrador seja bloqueado
        if (alvo[0] or '').upper() == 'ADMIN':
            return jsonify({'erro': 'Não é possível bloquear um administrador.'}), 403

        # bloqueia o usuário
        cur.execute(
            "UPDATE usuario SET bloqueado = 1 WHERE id_usuario = ?",
            (id_usuario,)
        )

        # salva a alteração
        con.commit()

        # retorna mensagem de sucesso
        return jsonify({'mensagem': 'Bloqueado!'}), 200

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# DESBLOQUEAR USUÁRIO
# ==========================================

# remove o bloqueio de um usuário
@app.route('/admin/desbloquear/<int:id_usuario>', methods=['POST'])
def desbloquear_usuario(id_usuario):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # apenas administradores podem desbloquear usuários
    if usuario['tipo'] != 'ADMIN':
        return jsonify({'erro': 'Apenas administradores'}), 403

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # remove o bloqueio e zera as tentativas de login
        cur.execute(
            "UPDATE usuario SET bloqueado = 0, tentativas_login = 0 WHERE id_usuario = ?",
            (id_usuario,)
        )

        # salva as alterações
        con.commit()

        # retorna mensagem de sucesso
        return jsonify({'mensagem': 'Desbloqueado!'}), 200

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# SOLICITAR RECUPERAÇÃO DE SENHA
# ==========================================

# envia um código para o e-mail do usuário recuperar a senha
@app.route('/solicitar_recuperacao', methods=['POST'])
def solicitar_recuperacao():
    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # recebe o e-mail enviado pelo front-end
        dados = request.get_json(silent=True) or request.form
        email = dados.get('email')

        # procura o usuário pelo e-mail
        cur.execute(
            "SELECT id_usuario FROM usuario WHERE email = ?",
            (email,)
        )
        user = cur.fetchone()

        # verifica se o e-mail existe
        if not user:
            return jsonify({'erro': 'E-mail não encontrado'}), 404

        # gera um código de 6 dígitos
        codigo = str(random.randint(100000, 999999))

        # define o tempo de validade do código
        expiracao = datetime.now() + timedelta(minutes=10)

        # salva o código no banco
        cur.execute("""
            INSERT INTO recuperar_senha
            (id_usuario, codigo, expiracao, utilizado)
            VALUES (?, ?, ?, 0)
        """, (user[0], codigo, expiracao))

        # salva as alterações
        con.commit()

        # envia o código por e-mail em segundo plano
        threading.Thread(
            target=enviando_email,
            args=(email, "Recuperar", f"Cód: {codigo}")
        ).start()

        # retorna mensagem de sucesso
        return jsonify({"mensagem": "E-mail enviado!"}), 200

    except Exception as e:

        # retorna erro caso aconteça algum problema
        return jsonify({"erro": f"Erro interno: {str(e)}"}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# REDEFINIR SENHA
# ==========================================

# altera a senha do usuário usando o código recebido por e-mail
@app.route('/redefinir_senha', methods=['POST'])
def redefinir_senha():
    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # recebe os dados enviados pelo front-end
        dados = request.get_json(silent=True) or request.form
        email = dados.get('email')
        codigo = dados.get('codigo')
        nova_senha = dados.get('nova_senha')

        # procura o usuário pelo e-mail
        cur.execute(
            "SELECT id_usuario, senha FROM usuario WHERE email = ?",
            (email,)
        )
        usuario = cur.fetchone()

        # verifica se o usuário existe
        if not usuario:
            return jsonify({'erro': 'Usuário não encontrado'}), 404

        id_u, senha_atual = usuario
        agora = datetime.now()

        # verifica se o código é válido e ainda não expirou
        cur.execute("""
            SELECT id_recuperacao
            FROM recuperar_senha
            WHERE id_usuario = ?
              AND codigo = ?
              AND utilizado = 0
              AND expiracao > ?
        """, (id_u, codigo, agora))

        if not cur.fetchone():
            return jsonify({'erro': 'Código inválido ou expirado'}), 400

        # verifica se a nova senha é forte
        if not validar_complexidade_senha(nova_senha):
            return jsonify({'erro': 'Senha fraca'}), 400

        # impede usar a mesma senha atual
        if checar_senha(nova_senha, senha_atual):
            return jsonify({
                'erro': 'A nova senha não pode ser igual à senha atual.'
            }), 400

        # impede reutilizar senhas antigas
        if verificar_reuso_senha(id_u, nova_senha, cur):
            return jsonify({
                'erro': 'Você não pode reutilizar uma das suas últimas 3 senhas.'
            }), 400

        # salva a senha antiga no histórico
        cur.execute("""
            INSERT INTO historico_senhas (id_usuario, senha_antiga)
            VALUES (?, ?)
        """, (id_u, senha_atual))

        # criptografa a nova senha
        senha_cripto = criptografar(nova_senha)

        # atualiza a senha e desbloqueia a conta
        cur.execute("""
            UPDATE usuario
            SET senha = ?, bloqueado = 0, tentativas_login = 0
            WHERE id_usuario = ?
        """, (senha_cripto, id_u))

        # marca o código de recuperação como utilizado
        cur.execute("""
            UPDATE recuperar_senha
            SET utilizado = 1
            WHERE id_usuario = ? AND codigo = ?
        """, (id_u, codigo))

        # salva as alterações
        con.commit()

        # retorna mensagem de sucesso
        return jsonify({"mensagem": "Senha alterada com sucesso!"}), 200

    except Exception as e:

        # retorna erro caso aconteça algum problema
        return jsonify({"erro": f"Erro interno: {str(e)}"}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# REENVIAR CÓDIGO DE CONFIRMAÇÃO
# ==========================================

# gera e envia um novo código de ativação da conta
@app.route('/reenviar_codigo', methods=['POST'])
def reenviar_codigo():
    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # recebe os dados enviados pelo front-end
        dados = request.get_json(silent=True) or request.form
        id_usuario = dados.get('id_usuario')
        email = dados.get('email')

        # procura o usuário pelo ID ou e-mail
        if id_usuario:
            cur.execute(
                "SELECT id_usuario, email, nome FROM usuario WHERE id_usuario = ?",
                (id_usuario,)
            )
        elif email:
            cur.execute(
                "SELECT id_usuario, email, nome FROM usuario WHERE email = ?",
                (email,)
            )
        else:
            return jsonify({'erro': 'Informe id_usuario ou email'}), 400

        user = cur.fetchone()

        # verifica se o usuário existe
        if not user:
            return jsonify({'erro': 'Usuário não encontrado'}), 404

        id_usuario, email, nome = user

        # invalida todos os códigos antigos
        cur.execute(
            "UPDATE confirmar_codigo SET utilizado = 1 WHERE id_usuario = ?",
            (id_usuario,)
        )

        # gera um novo código de confirmação
        novo_codigo = str(random.randint(100000, 999999))

        # salva o novo código no banco
        cur.execute(
            "INSERT INTO confirmar_codigo (id_usuario, codigo, utilizado) VALUES (?, ?, 0)",
            (id_usuario, novo_codigo)
        )

        # salva as alterações
        con.commit()

        # envia o novo código por e-mail
        threading.Thread(
            target=enviando_email,
            args=(
                email,
                "Reenvio - Ativação de Conta",
                f"Olá {nome}, seu novo código é: {novo_codigo}"
            )
        ).start()

        # retorna mensagem de sucesso
        return jsonify({
            'mensagem': 'Novo código enviado!',
            'id_usuario': id_usuario
        }), 200

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# LISTAR CHAMADOS
# ==========================================

# retorna os chamados cadastrados no sistema
@app.route('/chamados', methods=['GET'])
def listar_chamados():
    # verifica se o usuário está logado através do token
    usuario = verificar_token()

    # se não estiver logado, bloqueia o acesso
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # pega o texto digitado na barra de pesquisa
    # se não existir, usa uma string vazia
    busca = request.args.get('busca', '').strip()  # strip remove espaços

    # abre conexão com o banco de dados
    con = get_db_connection()
    cur = con.cursor()

    try:

        # monta o filtro da pesquisa

        # se o usuário digitou algo: exemplo: "Sala" vira "%Sala%" para procurar qualquer
        # texto que contenha "Sala" (o % significa qualquer quantidade de caracteres)
        if busca:
            filtro = f'%{busca}%'

        # se não digitou nada:
        # usa "%" para retornar todos os registros
        else:
            filtro = '%'

        # verifica se o usuário é administrador
        if usuario['tipo'] == 'ADMIN':

            # ADMIN pode visualizar todos os chamados
            cur.execute("""
                SELECT c.id_chamado,
                       c.patrimonio,
                       c.sala,
                       c.descricao,
                       c.data_abertura,
                       s.nome
                FROM chamado c


                LEFT JOIN status s
                    ON c.id_status = s.id_status


                WHERE (
                    UPPER(c.patrimonio) LIKE UPPER(?)
                    OR
                    UPPER(c.sala) LIKE UPPER(?)
                )

                ORDER BY c.data_abertura DESC
            """, (filtro, filtro))
            # O LIKE procura nos registros, fetchall() pega os resultados
            # UPPER() é uma função do SQL que transforma um texto em maiúsculo.
            # LIKE = procura por um padrão de texto.

        else:

            # PROFESSOR só pode visualizar os próprios chamados
            cur.execute("""
                SELECT c.id_chamado,
                       c.patrimonio,
                       c.sala,
                       c.descricao,
                       c.data_abertura,
                       s.nome
                FROM chamado c


                LEFT JOIN status s
                    ON c.id_status = s.id_status


                WHERE c.id_professor = ?


                AND (
                    UPPER(c.patrimonio) LIKE UPPER(?)
                    OR
                    UPPER(c.sala) LIKE UPPER(?)
                )


                ORDER BY c.data_abertura DESC
            """, (usuario['id'], filtro, filtro))

        # pega todos os resultados encontrados
        resultados = cur.fetchall()

        # transforma os dados do banco em JSON
        return jsonify([
            {
                # id do chamado
                'id_chamado': r[0],

                # número do patrimônio
                'patrimonio': r[1],

                # sala onde ocorreu o problema
                'sala': r[2],

                # descrição do problema
                'descricao': r[3],

                # data de abertura do chamado
                'data_abertura': str(r[4]),

                # status atual do chamado
                'status': r[5]
            }

            # executa para cada chamado encontrado
            for r in resultados

        ]), 200

    except Exception as e:

        # retorna erro caso aconteça algum problema
        return jsonify({
            'erro': str(e)
        }), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# cria um novo chamado de manutenção
@app.route('/criar_chamado', methods=['POST'])
def criar_chamado():
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # recebe os dados enviados pelo formulário
        sala = request.form.get('sala')

        # converte o código da sala para o nome correspondente
        sala = SALAS.get(sala, sala)

        patrimonio = request.form.get('patrimonio')
        descricao = request.form.get('descricao')

        # verifica se os campos obrigatórios foram preenchidos
        if not sala or not patrimonio or not descricao:
            return jsonify({
                'erro': 'Sala, patrimônio e descrição são obrigatórios.'
            }), 400

        # busca o primeiro status cadastrado no sistema
        cur.execute("SELECT FIRST 1 id_status FROM status")
        row = cur.fetchone()

        # verifica se existe algum status cadastrado
        if not row:
            return jsonify({
                'erro': 'Nenhum status cadastrado no banco de dados.'
            }), 500

        id_status = row[0]

        # variável que armazenará o caminho da imagem
        imagem_path = None

        # recebe a imagem enviada pelo usuário
        imagem = request.files.get('imagem')

        # salva a imagem caso tenha sido enviada
        if imagem:
            pasta = os.path.join('uploads', 'chamados')

            # cria a pasta se ela não existir
            os.makedirs(pasta, exist_ok=True)

            imagem_path = os.path.join(pasta, imagem.filename)

            # salva o arquivo
            imagem.save(imagem_path)

        # cria o chamado no banco de dados
        cur.execute("""
            INSERT INTO chamado (
                sala,
                patrimonio,
                descricao,
                imagem_problema,
                id_status,
                id_professor
            )
            VALUES (?, ?, ?, ?, ?, ?)
            RETURNING id_chamado
        """, (
            sala,
            patrimonio,
            descricao,
            imagem_path,
            id_status,
            usuario['id']
        ))

        # pega o ID do chamado criado
        id_chamado = cur.fetchone()[0]

        # salva as alterações
        con.commit()

        # retorna sucesso e o ID do chamado
        return jsonify({
            'mensagem': 'Chamado criado!',
            'id_chamado': id_chamado
        }), 201

    except Exception as e:
        print("ERRO:", e)
        con.rollback()
        return jsonify({'erro': str(e)}), 500


    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# EDITAR CHAMADO
# ==========================================

# atualiza as informações de um chamado existente
@app.route('/chamado/<int:id_chamado>', methods=['PUT'])
def editar_chamado(id_chamado):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # verifica quem é o dono do chamado
        cur.execute(
            "SELECT id_professor FROM chamado WHERE id_chamado = ?",
            (id_chamado,)
        )
        row = cur.fetchone()

        # verifica se o chamado existe
        if not row:
            return jsonify({'erro': 'Chamado não encontrado'}), 404

        # apenas o dono do chamado ou um administrador podem editar
        if usuario['tipo'] != 'ADMIN' and row[0] != usuario['id']:
            return jsonify({'erro': 'Não autorizado'}), 403

        # recebe os novos dados do chamado
        patrimonio = request.form.get('patrimonio', '').strip()
        sala = request.form.get('sala', '').strip()
        descricao = request.form.get('descricao', '').strip()

        # verifica se os campos obrigatórios foram preenchidos
        if not patrimonio or not sala or not descricao:
            return jsonify({
                'erro': 'Patrimônio, sala e descrição são obrigatórios.'
            }), 400

        # converte o código da sala para o nome correspondente
        sala_formatada = SALAS.get(sala, sala)

        # atualiza os dados do chamado
        cur.execute("""
            UPDATE chamado
            SET patrimonio = ?, sala = ?, descricao = ?
            WHERE id_chamado = ?
        """, (
            patrimonio,
            sala_formatada,
            descricao,
            id_chamado
        ))

        # verifica se foi enviada uma nova imagem
        imagem = request.files.get('imagem')

        if imagem:
            # cria a pasta se ela não existir
            pasta = os.path.join('uploads', 'chamados')
            os.makedirs(pasta, exist_ok=True)

            # salva a nova imagem
            imagem_path = os.path.join(pasta, imagem.filename)
            imagem.save(imagem_path)

            # atualiza o caminho da imagem no banco
            cur.execute(
                "UPDATE chamado SET imagem_problema = ? WHERE id_chamado = ?",
                (imagem_path, id_chamado)
            )

        # salva as alterações
        con.commit()

        # retorna mensagem de sucesso
        return jsonify({
            'mensagem': 'Chamado atualizado com sucesso!'
        }), 200

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# CRIAR STATUS
# ==========================================

# cria um novo status para os chamados
@app.route('/admin/criar_status', methods=['POST'])
def criar_status():
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # apenas administradores podem criar status
    if usuario['tipo'] != 'ADMIN':
        return jsonify({'erro': 'Apenas administradores'}), 403

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # recebe os dados enviados pelo front-end
        dados = request.get_json(silent=True) or request.form

        # pega o nome do novo status
        nome = dados.get('nome', '').strip()

        # verifica se o nome foi informado
        if not nome:
            return jsonify({
                'erro': 'Nome do status é obrigatório.'
            }), 400

        # verifica se já existe um status com esse nome
        cur.execute(
            "SELECT id_status FROM status WHERE UPPER(nome) = UPPER(?)",
            (nome,)
        )

        if cur.fetchone():
            return jsonify({'erro': 'Status já existe.'}), 409

        # cria o novo status
        cur.execute(
            "INSERT INTO status (nome) VALUES (?) RETURNING id_status",
            (nome,)
        )

        # pega o ID do status criado
        id_status = cur.fetchone()[0]

        # salva as alterações
        con.commit()

        # retorna sucesso
        return jsonify({
            'mensagem': 'Status criado!',
            'id_status': id_status
        }), 201

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# DETALHAR CHAMADO
# ==========================================

# mostra todas as informações de um chamado específico
@app.route('/chamado/<int:id_chamado>', methods=['GET'])
def detalhe_chamado(id_chamado):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # busca os dados do chamado
        cur.execute("""
            SELECT c.id_chamado, c.patrimonio, c.sala, c.descricao,
                   c.data_abertura, c.imagem_problema, s.nome,
                   c.id_professor, c.id_responsavel
            FROM chamado c
            LEFT JOIN status s ON c.id_status = s.id_status
            WHERE c.id_chamado = ?
        """, (id_chamado,))

        r = cur.fetchone()

        # verifica se o chamado existe
        if not r:
            return jsonify({'erro': 'Chamado não encontrado'}), 404

        # usuário comum só pode visualizar seus próprios chamados
        if usuario['tipo'] != 'ADMIN' and r[7] != usuario['id']:
            return jsonify({'erro': 'Não autorizado'}), 403

        # retorna os dados do chamado
        return jsonify({
            'id_chamado': r[0],
            'patrimonio': r[1],
            'sala': r[2],
            'descricao': r[3],
            'data_abertura': str(r[4]),
            'imagem': r[5],
            'status': r[6],
            'id_professor': r[7],
            'id_responsavel': r[8],
        }), 200

    except Exception as e:

        # retorna erro caso aconteça algum problema
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# LISTAR COMENTÁRIOS DE UM CHAMADO
# ==========================================

# mostra todos os comentários de um chamado
@app.route('/chamado/<int:id_chamado>/comentarios', methods=['GET'])
def listar_comentarios(id_chamado):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # busca os comentários do chamado e o nome de quem comentou
        cur.execute("""
            SELECT cm.id_comentario, cm.texto, cm.data_comentario, u.nome
            FROM comentario cm
            JOIN usuario u ON cm.id_usuario = u.id_usuario
            WHERE cm.id_chamado = ?
            ORDER BY cm.data_comentario ASC
        """, (id_chamado,))

        # retorna a lista de comentários
        return jsonify([
            {
                'id_comentario': r[0],
                'texto': r[1],
                'data': str(r[2]),
                'nome_usuario': r[3],
            }
            for r in cur.fetchall()
        ]), 200

    except Exception as e:

        # retorna erro caso aconteça algum problema
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# ADICIONAR COMENTÁRIO
# ==========================================

# adiciona um comentário em um chamado
@app.route('/chamado/<int:id_chamado>/comentario', methods=['POST'])
def adicionar_comentario(id_chamado):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # recebe os dados enviados pelo front-end
        dados = request.get_json(silent=True) or request.form

        # pega o texto do comentário
        texto = dados.get('texto', '').strip()

        # verifica se o comentário não está vazio
        if not texto:
            return jsonify({
                'erro': 'Comentário não pode estar vazio.'
            }), 400

        # salva o comentário no banco
        cur.execute("""
            INSERT INTO comentario (id_chamado, id_usuario, texto)
            VALUES (?, ?, ?)
            RETURNING id_comentario, data_comentario
        """, (id_chamado, usuario['id'], texto))

        # pega os dados do comentário criado
        row = cur.fetchone()

        # salva as alterações
        con.commit()

        # busca o nome do usuário que comentou
        cur.execute(
            "SELECT nome FROM usuario WHERE id_usuario = ?",
            (usuario['id'],)
        )

        nome = cur.fetchone()[0]

        # retorna os dados do comentário criado
        return jsonify({
            'id_comentario': row[0],
            'texto': texto,
            'data': str(row[1]),
            'nome_usuario': nome,
        }), 201

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# ATUALIZAR STATUS DO CHAMADO
# ==========================================

# altera o status de um chamado
@app.route('/chamado/<int:id_chamado>/status', methods=['PUT'])
def atualizar_status(id_chamado):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # apenas administradores podem alterar status
    if usuario['tipo'] != 'ADMIN':
        return jsonify({'erro': 'Apenas administradores'}), 403

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # recebe os dados enviados pelo front-end
        dados = request.get_json(silent=True) or request.form

        # pega o nome do novo status
        nome_status = dados.get('status', '').strip()

        # procura o status informado no banco
        cur.execute(
            "SELECT id_status FROM status WHERE nome = ?",
            (nome_status,)
        )

        row = cur.fetchone()

        # verifica se o status existe
        if not row:
            return jsonify({
                'erro': 'Status não encontrado.'
            }), 404

        # atualiza o status do chamado
        cur.execute(
            "UPDATE chamado SET id_status = ? WHERE id_chamado = ?",
            (row[0], id_chamado)
        )

        # salva as alterações
        con.commit()

        # retorna mensagem de sucesso
        return jsonify({
            'mensagem': 'Status atualizado!'
        }), 200

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# ATUALIZAR RESPONSÁVEL DO CHAMADO
# ==========================================

# define ou altera o responsável por um chamado
@app.route('/chamado/<int:id_chamado>/responsavel', methods=['PUT'])
def atualizar_responsavel(id_chamado):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # apenas administradores podem alterar o responsável
    if usuario['tipo'] != 'ADMIN':
        return jsonify({'erro': 'Apenas administradores'}), 403

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # recebe os dados enviados pelo front-end
        dados = request.get_json(silent=True) or request.form

        # pega o ID do responsável
        # se não for informado, recebe None (nulo)
        id_responsavel = dados.get('id_responsavel') or None

        # atualiza o responsável do chamado
        cur.execute(
            "UPDATE chamado SET id_responsavel = ? WHERE id_chamado = ?",
            (id_responsavel, id_chamado)
        )

        # salva as alterações
        con.commit()

        # retorna mensagem de sucesso
        return jsonify({
            'mensagem': 'Responsável atualizado!'
        }), 200

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# FINALIZAR CHAMADO
# ==========================================

# altera o status do chamado para finalizado
@app.route('/chamado/<int:id_chamado>/finalizar', methods=['PUT'])
def finalizar_chamado(id_chamado):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # apenas administradores podem finalizar chamados
    if usuario['tipo'] != 'ADMIN':
        return jsonify({'erro': 'Apenas administradores'}), 403

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # procura um status com nome parecido com "Finalizado"
        cur.execute("""
            SELECT id_status
            FROM status
            WHERE UPPER(nome) LIKE UPPER('%finaliz%')
        """)

        row = cur.fetchone()

        # se encontrou um status de finalizado
        if row:

            # atualiza o status e registra a data de finalização
            cur.execute("""
                UPDATE chamado
                SET id_status = ?,
                    data_finalizacao = CURRENT_TIMESTAMP
                WHERE id_chamado = ?
            """, (row[0], id_chamado))

        else:

            # se não existir status de finalizado,
            # usa o último status cadastrado
            cur.execute("""
                UPDATE chamado
                SET id_status = (
                    SELECT MAX(id_status)
                    FROM status
                )
                WHERE id_chamado = ?
            """, (id_chamado,))

        # salva as alterações
        con.commit()

        # retorna mensagem de sucesso
        return jsonify({
            'mensagem': 'Chamado finalizado!'
        }), 200

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# EXCLUIR CHAMADO
# ==========================================

# remove um chamado do sistema
@app.route('/chamado/<int:id_chamado>', methods=['DELETE'])
def excluir_chamado(id_chamado):
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # busca o dono do chamado e a imagem vinculada
        cur.execute(
            "SELECT id_professor, imagem_problema FROM chamado WHERE id_chamado = ?",
            (id_chamado,)
        )

        row = cur.fetchone()

        # verifica se o chamado existe
        if not row:
            return jsonify({'erro': 'Chamado não encontrado'}), 404

        # apenas o dono do chamado ou um ADMIN podem excluir
        if usuario['tipo'] != 'ADMIN' and row[0] != usuario['id']:
            return jsonify({'erro': 'Não autorizado'}), 403

        # remove todos os comentários do chamado
        cur.execute(
            "DELETE FROM comentario WHERE id_chamado = ?",
            (id_chamado,)
        )

        # remove o chamado
        cur.execute(
            "DELETE FROM chamado WHERE id_chamado = ?",
            (id_chamado,)
        )

        # remove a imagem do disco, se existir
        if row[1] and os.path.exists(row[1]):
            os.remove(row[1])

        # salva as alterações
        con.commit()

        # retorna mensagem de sucesso
        return jsonify({
            'mensagem': 'Chamado excluído!'
        }), 200

    except Exception as e:

        # desfaz alterações em caso de erro
        con.rollback()

        # retorna mensagem de erro
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()


# ==========================================
# LISTAR STATUS
# ==========================================

# retorna todos os status cadastrados no sistema
@app.route('/status', methods=['GET'])
def listar_status():
    # verifica se o usuário está logado
    usuario = verificar_token()

    # impede acesso sem autenticação
    if not usuario:
        return jsonify({'erro': 'Não autorizado'}), 401

    # abre conexão com o banco
    con = get_db_connection()
    cur = con.cursor()

    try:

        # busca todos os status cadastrados
        cur.execute("""
            SELECT id_status, nome
            FROM status
            ORDER BY id_status
        """)

        # retorna a lista de status
        return jsonify([
            {
                'id_status': r[0],
                'nome': r[1]
            }
            for r in cur.fetchall()
        ]), 200

    except Exception as e:

        # retorna erro caso aconteça algum problema
        return jsonify({'erro': str(e)}), 500

    finally:

        # fecha a conexão com o banco
        con.close()