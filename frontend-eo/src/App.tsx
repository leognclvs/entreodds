import { Navigate, Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";
import { legacyGamesEnabled, legacyPagesEnabled } from "@/config/productFeatures";

import { AdminLayout } from "@/layouts/AdminLayout";
import { MainLayout } from "@/layouts/MainLayout";
import Analises from "@/pages/Analises";
import ArticleDetail from "@/pages/ArticleDetail";
import ArticleDetailByPath from "@/pages/ArticleDetailByPath";
import BolaoPage from "@/pages/BolaoPage";
import Comunidade from "@/pages/Comunidade";
import CreateBolao from "@/pages/CreateBolao";
import BroadcastOutput from "@/pages/BroadcastOutput";
import Estatisticas from "@/pages/Estatisticas";
import Feed from "@/pages/Feed";
import Ferramentas from "@/pages/Ferramentas";
import Home from "@/pages/Home";
import InvitePage from "@/pages/InvitePage";
import Loja from "@/pages/Loja";
import Login from "@/pages/Login";
import MatchPage from "@/pages/MatchPage";
import Noticias from "@/pages/Noticias";
import NotFound from "@/pages/NotFound";
import PlayerPage from "@/pages/PlayerPage";
import RefereePage from "@/pages/RefereePage";
import Probabilidades from "@/pages/Probabilidades";
import Premium from "@/pages/Premium";
import Studio from "@/pages/Studio";
import Profile from "@/pages/Profile";
import Register from "@/pages/Register";
import Regulamento from "@/pages/Regulamento";
import Reputacao from "@/pages/Reputacao";
import Settings from "@/pages/Settings";
import TeamPage from "@/pages/TeamPage";
import AdminAnalytics from "@/pages/admin/AdminAnalytics";
import AdminArticleForm from "@/pages/admin/AdminArticleForm";
import AdminArticles from "@/pages/admin/AdminArticles";
import AdminBoloes from "@/pages/admin/AdminBoloes";
import AdminDashboard from "@/pages/admin/AdminDashboard";
import AdminLiga from "@/pages/admin/AdminLiga";
import AdminLoja from "@/pages/admin/AdminLoja";
import AdminRanking from "@/pages/admin/AdminRanking";
import AdminSofascore from "@/pages/admin/AdminSofascore";
import AdminTransmissao from "@/pages/admin/AdminTransmissao";
import AdminCatalog from "@/pages/admin/AdminCatalog";
import AdminColeta from "@/pages/admin/AdminColeta";
import AdminMatchForm from "@/pages/admin/AdminMatchForm";

function DormantFeature({ children }: { children: ReactNode }) {
  return legacyGamesEnabled ? children : <NotFound />;
}

export default function App() {
  return (
    <Routes>
      <Route path="transmissao/saida" element={<BroadcastOutput />} />
      <Route element={<MainLayout />}>
        <Route index element={<Home />} />
        <Route path="probabilidades" element={<Probabilidades />} />
        <Route path="odds" element={<Navigate to="/probabilidades" replace />} />
        <Route path="estatisticas" element={<Estatisticas />} />
        <Route path="estatisticas/:competitionId" element={<Estatisticas />} />
        <Route path="times/:teamId" element={<TeamPage />} />
        <Route path="jogadores/:playerId" element={<PlayerPage />} />
        <Route path="arbitros/:refereeName" element={<RefereePage />} />
        <Route path="partidas/:matchId" element={<MatchPage />} />
        <Route path="noticias" element={<Noticias />} />
        <Route path="analises" element={<Analises />} />
        <Route path="artigo/:slug" element={<ArticleDetail />} />
        <Route path="football/:category/:competitionSlug/:number" element={<ArticleDetailByPath />} />
        <Route path="entrar" element={<Login />} />
        <Route path="studio" element={<Studio />} />
        <Route path="estudio" element={<Navigate to="/studio" replace />} />

        <Route path="cadastro" element={<Register />} />
        <Route path="convite/:code" element={<InvitePage />} />
        <Route path="perfil/:username" element={<Profile />} />
        <Route path="configuracoes" element={<Settings />} />
        <Route path="feed" element={<Feed />} />
        <Route path="premium" element={<Premium />} />
        <Route path="loja" element={<Loja />} />

        {/* IDEIA FUTURA (legacyPagesEnabled): tudo ligado a apostas/palpites — comunidade (bolões, ranking e liga), regulamento e reputação; e "Minhas Ferramentas" (retirada do menu a pedido). */}
        {legacyPagesEnabled && (
          <>
            <Route path="comunidade" element={<Comunidade />} />
            <Route path="ferramentas" element={<Ferramentas />} />
            <Route path="boloes/criar" element={<DormantFeature><CreateBolao /></DormantFeature>} />
            <Route path="bolao/:id" element={<DormantFeature><BolaoPage /></DormantFeature>} />
            <Route path="regulamento" element={<Regulamento />} />
            <Route path="reputacao" element={<Reputacao />} />
          </>
        )}

        <Route path="admin" element={<AdminLayout />}>
          <Route index element={<AdminDashboard />} />
          <Route path="conteudo" element={<AdminArticles />} />
          <Route path="conteudo/novo" element={<AdminArticleForm />} />
          <Route path="conteudo/:slug" element={<AdminArticleForm />} />
          <Route path="sofascore" element={<AdminSofascore />} />
          <Route path="catalogo" element={<AdminCatalog />} />
          <Route path="partidas" element={<AdminColeta />} />
          <Route path="coleta" element={<Navigate to="/admin/partidas" replace />} />
          <Route path="coleta/nova" element={<AdminMatchForm />} />
          <Route path="coleta/automatica" element={<Navigate to="/admin/sofascore" replace />} />
          <Route path="coleta/:id" element={<AdminMatchForm />} />
          <Route path="analises" element={<AdminAnalytics />} />
          <Route path="transmissao" element={<AdminTransmissao />} />
          <Route path="loja" element={<AdminLoja />} />
          {/* IDEIA FUTURA (legacyPagesEnabled): bolões, ranking e liga. */}
          {legacyPagesEnabled && (
            <>
              <Route path="boloes" element={<DormantFeature><AdminBoloes /></DormantFeature>} />
              <Route path="ranking" element={<AdminRanking />} />
              <Route path="liga" element={<AdminLiga />} />
            </>
          )}
        </Route>

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
