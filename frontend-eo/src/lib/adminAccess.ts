/**
 * Allowlist de e-mails com acesso ao painel administrativo do site
 * (`/admin/*` no frontend — NÃO é o Django Admin, que é uma área
 * totalmente separada em `/admin/` no backend e já é protegida por
 * `is_staff`/`is_superuser` nativamente).
 *
 * Este painel é sobre outra coisa: uma área de gestão dentro do PRÓPRIO
 * site React, pensada para quem edita conteúdo/dados no dia a dia sem
 * precisar abrir o Django Admin. Por enquanto, só a conta de teste
 * (`teste@entreodds.com.br`, staff + Premium, já criada) tem acesso —
 * a lista é hardcoded de propósito nesta fase inicial; se crescer, vira
 * um campo de configuração no backend (`apps.accounts.SiteConfig` já
 * existe e seria o lugar natural).
 */
const ADMIN_EMAILS = ["teste@entreodds.com.br"];

export function isAdminEmail(email: string | null | undefined): boolean {
  return email != null && ADMIN_EMAILS.includes(email.toLowerCase());
}
