# Prompt: integrar Instagram, Facebook, TikTok e YouTube

Cole o texto abaixo numa conversa com o Claude que tenha acesso ao repositório
`corretor-fettuccia/imoplace-videos` e à extensão do Chrome.

---

Você vai colocar em produção a publicação automática dos vídeos de imóveis do
repositório GitHub `corretor-fettuccia/imoplace-videos`. Hoje o projeto já gera
os vídeos pelo GitHub Actions (workflow `gerar-videos.yml`) e já tem
`publicar.py`, que publica no Facebook e no Instagram pela API da Meta, usando um
link público do GitHub Pages. Falta configurar as contas e acrescentar o TikTok e
o YouTube.

## Contexto

- Sou o Roberto Fettuccia, corretor (CRECI 83599F), dono do site imoplace.com.br.
- Contas: página do Facebook "Imoplace"
  (facebook.com/profile.php?id=61597439662849), Instagram @roberto.fettuccia
  (conta profissional ligada a essa página), meu TikTok e meu canal do YouTube.
- Use a extensão do Chrome para as telas de configuração. Login, senha,
  autenticação em dois fatores e as telas de "Permitir" ficam comigo: pare e me
  chame nessas horas.
- Nunca escreva tokens, senhas ou chaves no código, em commits ou no chat. Tudo
  vai direto para **Settings > Secrets and variables > Actions** do repositório.

## Etapa 1: GitHub Pages

Em **Settings > Pages**, deixe o campo **Source** como **GitHub Actions**. É de lá
que a Meta baixa o vídeo.

## Etapa 2: Meta (Facebook e Instagram)

1. Em developers.facebook.com, crie um app do tipo **Empresa** ligado ao meu
   portfólio empresarial.
2. Peça estas permissões: `pages_show_list`, `pages_read_engagement`,
   `pages_manage_posts`, `instagram_basic`, `instagram_content_publish` e
   `business_management`. Como sou administrador do app e da página, ele pode
   ficar em modo de desenvolvimento.
3. No Explorador da Graph API, gere um token de usuário. Troque por um token de
   longa duração e, com ele, pegue o **token da página Imoplace** (esse não expira).
4. Descubra o ID da página e o ID da conta do Instagram:
   `GET /{page-id}?fields=instagram_business_account`.
5. Grave nos Secrets: `META_TOKEN`, `FB_PAGE_ID` e `IG_USER_ID`.
6. Confira o token no Depurador de Token de Acesso: tipo "Página", sem data de
   expiração e com as permissões acima.

## Etapa 3: TikTok

1. Em developers.tiktok.com, crie um app, adicione o **Login Kit** e a
   **Content Posting API** e peça os escopos `user.info.basic`, `video.upload` e
   `video.publish`.
2. Faça o fluxo OAuth com a minha conta e guarde o **refresh token**. O access
   token dura 24 horas, então o script precisa renovar o access token a cada
   execução usando o refresh token.
3. Grave nos Secrets: `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` e
   `TIKTOK_REFRESH_TOKEN`.
4. No código, envie por `FILE_UPLOAD`, porque `PULL_FROM_URL` exige verificar o
   domínio do link. Enquanto o app não passar pela auditoria do TikTok, use o
   envio como **rascunho** (endpoint `/v2/post/publish/inbox/video/init/`): o vídeo
   cai nas notificações do meu app, onde eu ponho uma música do TikTok e publico.
   Depois da auditoria, troque para a publicação direta.

## Etapa 4: YouTube (Shorts)

1. No Google Cloud Console, crie um projeto e ative a **YouTube Data API v3**.
2. Configure a tela de consentimento OAuth como "Externo" e **publique em
   produção**. Em modo de teste, o refresh token expira em 7 dias.
3. Crie um cliente OAuth do tipo "App para computador" e faça o fluxo com a minha
   conta do YouTube, escopo `https://www.googleapis.com/auth/youtube.upload`, para
   pegar o refresh token.
4. Grave nos Secrets: `YT_CLIENT_ID`, `YT_CLIENT_SECRET` e `YT_REFRESH_TOKEN`.
5. Avise-me de dois limites: vídeos enviados por um projeto que ainda não passou
   pela auditoria do YouTube ficam **privados**, até a auditoria (pedida no
   formulário de auditoria da API) ser aprovada; e a cota padrão é de 10.000
   unidades por dia, com cada envio custando cerca de 1.600 unidades.
6. Publique como Short: título = título do anúncio + "#Shorts", e descrição = o
   texto do arquivo `-legenda.txt`.

## Etapa 5: código

1. Em `publicar.py`, acrescente `publicar_tiktok()` e `publicar_youtube()`, no
   mesmo padrão das funções da Meta: cada rede só roda se os Secrets dela
   existirem, uma rede com erro não impede as outras, e cada post fica anotado em
   `dados/publicados.json` (campo `redes`).
2. No workflow, passe os novos Secrets como variáveis de ambiente e acrescente
   uma entrada `redes` (padrão: `facebook,instagram,tiktok,youtube`).
3. Ligue o agendamento: até 4 vídeos por dia, um por execução, nos horários
   [PREENCHER, por exemplo 11h, 14h, 17h e 20h de Brasília], sempre depois dos
   posts das matérias. Cada execução agendada gera, registra e publica 1 imóvel.
   No cron, use horários em UTC (Brasília é UTC−3).

## Etapa 6: teste

1. Rode uma vez pelo **Run workflow**, com **Publicar** marcado e **limite 1**.
2. Confira o post em cada rede e me mostre o link de cada um.
3. Só ligue o agendamento depois que eu aprovar esse primeiro post.
4. Atualize o README com o passo a passo de como renovar cada chave, caso alguma
   pare de funcionar.

Se alguma etapa travar por causa de uma aprovação ou de um formulário de
auditoria, deixe essa rede desligada, siga com as outras e me diga exatamente o
que falta.
