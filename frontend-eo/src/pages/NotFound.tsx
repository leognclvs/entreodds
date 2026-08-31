import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="flex flex-col items-center justify-center py-24 text-center">
      <p className="font-serif text-6xl font-black text-stone-300">404</p>
      <p className="mt-4 text-stone-500">Esta página não existe.</p>
      <Link to="/" className="mt-6 border border-stone-300 px-4 py-2 text-xs font-semibold tracking-wider text-stone-700 uppercase hover:border-stone-900">
        Voltar para a home
      </Link>
    </div>
  );
}
