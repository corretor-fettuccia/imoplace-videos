# imoplace-videos

Gera vídeos verticais (Reels, TikTok, Facebook, Shorts) dos imóveis e das
notícias publicados no [imoplace.com.br](https://imoplace.com.br), sem trabalho
manual. O site é só lido, nada é alterado nele.

## Automático (Imoplace 5.0.0)

No painel (CORE), cada imóvel e cada notícia têm a seção **Vídeo para redes
sociais**: **Gerar vídeo de postagem** e **Quando publicar** (*Publicar agora*
ou *Agendado*, com data e hora de Brasília). Desmarcado = sem vídeo.

- O site publica a página e lista a opção nos catálogos públicos
  (`/catalogo.json` e `/noticias/catalogo.json`).
- No fim da publicação, o site avisa este repositório (Secret
  `VIDEOS_DISPATCH_TOKEN` no repositório IMOPLACE). Sem o aviso, este
  repositório confere sozinho a cada 30 minutos.
- Entra só o que está marcado, já está no site e chegou a hora. Vendido não entra.
- **Imóvel:** publica de novo a cada 30 dias, ou antes se o preço mudar.
- **Notícia:** uma vez só (de novo apenas se for reagendada para depois da
  última postagem). Precisa ter imagem de capa.
- No máximo 4 vídeos por execução; o resto sai na seguinte.

**Narração do segundo slide (Imoplace 5.2.0, só imóveis):** no CORE, com
*Gerar vídeo de postagem* marcado, o campo opcional **Narração do segundo
slide** (texto livre: preço, entrada, parcela, diferencial) vai no catálogo
como `video.narracao2`. O primeiro slide continua narrando o título (hero); o
segundo slide narra esse texto com a mesma voz e fica na tela o tempo previsto
ou, se a fala for mais longa, até ela terminar (o vídeo cresce junto). Campo
vazio = vídeo como antes. Teste local: `python gerar_videos.py --demo
--narracao2 "Entrada de 20 mil reais."`.

**Vídeo da notícia** (`videos/noticia.py`): só a imagem de capa; barra laranja
de abertura, título palavra por palavra, capa que vira miniatura com a
descrição em destaque, pergunta de gancho (o primeiro subtítulo `##` da
matéria, se houver) e fechamento com o slogan "Os melhores negócios nascem de
análises minuciosas. Se informe mais no Imoplace.", o logo e o site. Sem
telefone: notícia é fonte de informação. Trilha da pasta `musicas-noticias/`
(estilo breaking news; vazia = músicas gerais) e narração Edge TTS.

**Legendas:** curtas, sem avisos. Imóvel: título, dados, link e hashtags de
tipo, cidade, bairro e grupo/empreendimento. Notícia: título, resumo, link da
matéria e hashtags das palavras-chave (campo TAGS) e da categoria.

## Como o vídeo fica

1. **Gancho:** o título do anúncio, grande, sobre a melhor foto.
2. **Tour:** cada foto desliza devagar na horizontal e, perto do fim, troca
   rápido para a próxima, com um desfoque de movimento. Foto em pé ganha um
   zoom leve, sem esticar. Uma etiqueta por foto mostra um dado só, como
   "2 dormitórios" ou "Mobiliado".
3. **Ficha:** valor em destaque, mais tipo, área, cômodos e local.
4. **Fechamento:** fundo laranja; o logo da Imoplace e a foto do corretor, em
   círculos, entram por lados opostos e se cruzam até ficar lado a lado. Abaixo:
   imoplace.com.br, nome, WhatsApp, CRECI, "Simule seu financiamento" e o código.

**Áudio:** a música toca sozinha no primeiro segundo. Depois entra a narração
(Edge TTS, voz sorteada entre Francisca e Antonio), que lê o título de SEO da página sem o "| ImoPlace",
e a música baixa para 20% do volume. A legenda aparece palavra por palavra,
junto com a voz.

## Como gerar pelo GitHub

1. Abra a aba **Actions**, depois **Gerar vídeos dos imóveis** e **Run workflow**.
2. Preencha os campos e clique no botão verde:
   - **Link de um imóvel:** deixe vazio para pegar o próximo imóvel sem vídeo.
   - **Quantos vídeos gerar:** padrão 1.
   - **Registrar como feito:** marque para o imóvel não se repetir por 30 dias,
     a não ser que o preço mude.
3. No fim da execução, o vídeo fica em MP4, sem zip, na página **Releases >
   Vídeos dos imóveis** (`/releases/tag/videos`). O resumo da execução traz o
   link direto de cada vídeo e do `-legenda.txt` com o texto do post. Se gerar
   de novo o vídeo do mesmo imóvel, o arquivo é substituído.

Com o link vazio, a execução manual usa a agenda (o que o CORE marcou para
vídeo e já chegou a hora). As execuções automáticas geram, registram e publicam.

## Publicar no Facebook e no Instagram

Com a opção **Publicar** marcada, o vídeo vai para um link público no GitHub
Pages e é publicado na página do Facebook e como Reels no Instagram, com o
texto da legenda. Precisa de duas configurações, feitas uma vez:

1. **GitHub Pages:** em **Settings > Pages**, no campo **Source**, escolha
   **GitHub Actions**.
2. **Chaves da Meta:** em **Settings > Secrets and variables > Actions**, crie:
   - `META_TOKEN`: token de longa duração da página Imoplace, com as permissões
     `pages_manage_posts`, `pages_read_engagement`, `instagram_basic` e
     `instagram_content_publish`;
   - `FB_PAGE_ID`: o ID da página Imoplace no Facebook;
   - `IG_USER_ID`: o ID da conta do Instagram ligada à página.

Sem as chaves, a etapa de publicação só avisa e não publica nada.

## Publicar no YouTube (Shorts) e no TikTok (rascunho)

- **YouTube:** vai como Short, com o título do anúncio + `#Shorts` e a legenda na
  descrição. Enquanto o projeto do Google Cloud não passar pela
  [auditoria da API do YouTube](https://support.google.com/youtube/contact/yt_api_form),
  os vídeos ficam travados como **Privado**.
- **TikTok:** vai como **rascunho** para as notificações do app (nesse modo a API
  não aceita legenda). Abra o app, cole o texto do `-legenda.txt` e publique.

Configuração, feita uma vez:

1. **Google Cloud:** ative a YouTube Data API v3, deixe a tela de consentimento
   OAuth **em produção** (em teste, a conexão vence em 7 dias) e crie um cliente
   OAuth do tipo **Aplicativo da Web**.
2. **TikTok:** em developers.tiktok.com, crie um app com Login Kit e Content
   Posting API, escopos `user.info.basic` e `video.upload`.
3. Rode **Actions > Publicar página de conexão (YouTube e TikTok)**. O resumo
   mostra o endereço `.../imoplace-videos/conectar/`: cadastre-o como **URI de
   redirecionamento** no Google e no TikTok.
4. Abra a página, entre com cada conta e copie o refresh token que ela gerar. A
   página roda só no navegador: nenhum segredo passa pelo GitHub nem fica gravado.
5. Em **Settings > Secrets and variables > Actions**, crie: `YT_CLIENT_ID`,
   `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, `TIKTOK_CLIENT_KEY`,
   `TIKTOK_CLIENT_SECRET` e `TIKTOK_REFRESH_TOKEN`. O log avisa quando
   faltarem menos de 30 dias para a conexão do TikTok vencer.
6. O TikTok troca o refresh token a cada uso. Para o novo ser guardado sozinho, crie
   um fine-grained token do GitHub só para este repositório, com a permissão
   **Secrets: Read and write**, e grave-o no Secret `SECRETS_TOKEN`.

No formulário de **Gerar vídeos dos imóveis**, o campo **Onde publicar** escolhe
as redes. Rede sem chaves é pulada sem dar erro.

## Publicar no LinkedIn (só as notícias)

Sai no perfil pessoal, com o vídeo, a legenda e o link da matéria. No app do LinkedIn,
ative **Share on LinkedIn** e **Sign In with LinkedIn using OpenID Connect**, gere o token em
<https://www.linkedin.com/developers/tools/oauth/token-generator> (escopos `openid`, `profile`
e `w_member_social`) e grave-o no Secret `LINKEDIN_TOKEN`. **Vale 60 dias**: depois, gere outro.

## Limpeza dos vídeos

**Limpar vídeos já publicados** (`limpar_videos.py`) apaga da página de downloads o
vídeo publicado há mais de 24 horas. Se alguma rede falhou, ele fica 7 dias, para dar
para reenviar. A legenda (`.txt`) fica 7 dias. Vídeo nunca publicado não é apagado, e
`dados/publicados.json` não é alterado.

## Ajustes

Em `config.json`:

- `creci` e `whatsapp`: aparecem no fechamento do vídeo e na legenda (em branco, a linha não aparece);
- `cor_destaque`: a cor das etiquetas, da barra e do preço (use `auto` para tirar do logo);
- `logo_url`: o logo usado no último quadro (ou coloque um `assets/logo.png`);
- `foto_corretor`: a foto do corretor no último quadro (padrão `assets/corretor.jpg`);
- `vozes` e `velocidade_voz`: as vozes sorteadas na narração e a velocidade;
- `max_fotos`, `dias_para_repetir` e `hashtags`.

## Pronúncia das palavras

O arquivo `pronuncia.txt` diz como a voz deve falar cada palavra, uma por linha:
`palavra escrita = como falar`. Em **[SÓ NA VOZ]** a tela continua com a palavra
escrita (Imoplace → Imopleice); em **[NA VOZ E NA LEGENDA]** a legenda falada também
mostra por extenso (POA → Porto Alegre).

Para ouvir, rode **Testar vozes da narração** na aba **Actions** e baixe
**Artifacts > pronuncia**: cada palavra é falada antes e depois da troca.

## Testar outras vozes

Na aba **Actions**, rode **Testar vozes da narração**. Ele gera um MP3 de cada
voz em português lendo um texto de exemplo (você pode trocar o texto e a
velocidade). Baixe em **Artifacts > vozes**. O arquivo `LISTA-DE-VOZES.txt` traz
os nomes.

Para usar a voz escolhida, copie o nome dela para o campo **Voz** do
**Run workflow** (só naquela execução) ou para a lista `vozes` no
`config.json` (entra no sorteio).

## Músicas

Coloque arquivos `.mp3` na pasta `musicas/` (imóveis) e em `musicas-noticias/`
(notícias, estilo breaking news), só com músicas liberadas para uso
comercial (por exemplo, da biblioteca gratuita do Pixabay). O script sorteia
uma por vídeo, sem repetir as últimas. Sem nenhuma música, o vídeo sai só
com a narração.

## Controle

`dados/publicados.json` guarda cada imóvel e notícia que já virou vídeo, com a
data, o momento da postagem e (imóvel) o preço. `dados/musicas.json` guarda as últimas músicas usadas.

## Rodar no computador

```bash
pip install -r requirements.txt   # e o FFmpeg instalado
python gerar_videos.py --demo     # vídeo de teste com fotos fictícias
python gerar_videos.py --url https://imoplace.com.br/imoveis/...-1052/
```

As fontes (Inter, licença OFL) ficam em `assets/fonts/`.
