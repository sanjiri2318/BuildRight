import { Banner } from "./components/Header";
import Editor from "./pages/Editor";
import Login from "./pages/Login";
import Projects from "./pages/Projects";
import Rules from "./pages/Rules";
import { useStore } from "./store/planStore";

export default function App() {
  const page = useStore((s) => s.page);
  return (
    <>
      {page.name === "login" && <Login />}
      {page.name === "projects" && <Projects />}
      {page.name === "rules" && <Rules />}
      {page.name === "editor" && <Editor key={page.id} id={page.id} />}
      <Banner />
    </>
  );
}
