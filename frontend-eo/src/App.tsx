import { Route, Routes } from "react-router-dom";

import { AdminLayout } from "@/layouts/AdminLayout";
import { MainLayout } from "@/layouts/MainLayout";
import Analises from "@/pages/Analises";
import ArticleDetail from "@/pages/ArticleDetail";
import ArticleDetailByPath from "@/pages/ArticleDetailByPath";
import BolaoPage from "@/pages/BolaoPage";
import Comunidade from "@/pages/Comunidade";
import CreateBolao from "@/pages/CreateBolao";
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
import Odds from "@/pages/Odds";
import PlayerPage from "@/pages/PlayerPage";
import Premium from "@/pages/Premium";
import Profile from "@/pages/Profile";
import Register from "@/pages/Register";
import Regulamento from "@/pages/Regulamento";
import Reputacao from "@/pages/Reputacao";
import Settings from "@/pages/Settings";
import TeamPage from "@/pages/TeamPage";
import AdminAnalytics from "@/pages/admin/AdminAnalytics";
import AdminApiFootball from "@/pages/admin/AdminApiFootball";
import AdminArticleForm from "@/pages/admin/AdminArticleForm";
import AdminArticles from "@/pages/admin/AdminArticles";
import AdminCatalog from "@/pages/admin/AdminCatalog";
import AdminColeta from "@/pages/admin/AdminColeta";
import AdminColetaAutomatica from "@/pages/admin/AdminColetaAutomatica";
import AdminOddspedia from "@/pages/admin/AdminOddspedia";
import AdminBoloes from "@/pages/admin/AdminBoloes";
import AdminDashboard from "@/pages/admin/AdminDashboard";
import AdminLiga from "@/pages/admin/AdminLiga";
import AdminLoja from "@/pages/admin/AdminLoja";
import AdminMatchForm from "@/pages/admin/AdminMatchForm";
import AdminOdds from "@/pages/admin/AdminOdds";
import AdminOddsForm from "@/pages/admin/AdminOddsForm";
import AdminPredictions from "@/pages/admin/AdminPredictions";
import AdminRanking from "@/pages/admin/AdminRanking";

export default function App() {
  return (
    <Routes>
      <Route element={<MainLayout />}>
        <Route index element={<Home />} />
        <Route path="noticias" element={<Noticias />} />
        <Route path="analises" element={<Analises />} />
        <Route path="estatisticas" element={<Estatisticas />} />
        <Route path="estatisticas/:competitionId" element={<Estatisticas />} />
        <Route path="times/:teamId" element={<TeamPage />} />
        <Route path="jogadores/:playerId" element={<PlayerPage />} />
        <Route path="partidas/:matchId" element={<MatchPage />} />
        <Route path="odds" element={<Odds />} />
        <Route path="artigo/:slug" element={<ArticleDetail />} />
        <Route path="football/:category/:competitionSlug/:number" element={<ArticleDetailByPath />} />
        <Route path="entrar" element={<Login />} />
        <Route path="cadastro" element={<Register />} />
        <Route path="convite/:code" element={<InvitePage />} />
        <Route path="perfil/:username" element={<Profile />} />
        <Route path="configuracoes" element={<Settings />} />
        <Route path="feed" element={<Feed />} />
        <Route path="ferramentas" element={<Ferramentas />} />
        <Route path="comunidade" element={<Comunidade />} />
        <Route path="boloes/criar" element={<CreateBolao />} />
        <Route path="bolao/:id" element={<BolaoPage />} />
        <Route path="premium" element={<Premium />} />
        <Route path="loja" element={<Loja />} />
        <Route path="regulamento" element={<Regulamento />} />
        <Route path="reputacao" element={<Reputacao />} />

        <Route path="admin" element={<AdminLayout />}>
          <Route index element={<AdminDashboard />} />
          <Route path="conteudo" element={<AdminArticles />} />
          <Route path="conteudo/novo" element={<AdminArticleForm />} />
          <Route path="conteudo/:slug" element={<AdminArticleForm />} />
          <Route path="odds" element={<AdminOdds />} />
          <Route path="odds/nova" element={<AdminOddsForm />} />
          <Route path="odds/:id" element={<AdminOddsForm />} />
          <Route path="catalogo" element={<AdminCatalog />} />
          <Route path="ligas-api" element={<AdminApiFootball />} />
          <Route path="coleta" element={<AdminColeta />} />
          <Route path="coleta/automatica" element={<AdminColetaAutomatica />} />
          <Route path="coleta/oddspedia" element={<AdminOddspedia />} />
          <Route path="coleta/nova" element={<AdminMatchForm />} />
          <Route path="coleta/:id" element={<AdminMatchForm />} />
          <Route path="previsoes" element={<AdminPredictions />} />
          <Route path="analises" element={<AdminAnalytics />} />
          <Route path="loja" element={<AdminLoja />} />
          <Route path="boloes" element={<AdminBoloes />} />
          <Route path="ranking" element={<AdminRanking />} />
          <Route path="liga" element={<AdminLiga />} />
        </Route>

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
