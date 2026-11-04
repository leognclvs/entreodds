/**
 * As 4 seções principais do site — lista compartilhada entre `Header` e
 * `Navbar`, porque os dois precisam saber "qual seção está ativa agora"
 * para o comportamento descrito abaixo (ideia nova, não existe no site
 * original):
 *
 * - Fora da Home, o nome da seção ativa substitui "Entre Odds" no título
 *   grande do Header (ex.: em `/noticias`, o título vira "NOTÍCIAS").
 * - Essa mesma seção some da lista de links da Navbar (já que o nome dela
 *   já está sendo exibido, gigante, logo acima) — os links restantes
 *   recentralizam sozinhos, e um link "Home" aparece separado à esquerda
 *   para voltar à página inicial.
 */
export const NAV_LINKS = [
  { to: "/noticias", label: "Notícias" },
  { to: "/analises", label: "Análises" },
  { to: "/estatisticas", label: "Estatísticas" },
  { to: "/probabilidades", label: "Probabilidades" },
  { to: "/estudio", label: "Estúdio" },
];

/** Encontra o link de navegação correspondente ao caminho atual, se houver (undefined na Home ou em qualquer rota fora das 4 seções principais). */
export function findActiveNavLink(pathname: string) {
  return NAV_LINKS.find((link) => pathname === link.to || pathname.startsWith(`${link.to}/`));
}
