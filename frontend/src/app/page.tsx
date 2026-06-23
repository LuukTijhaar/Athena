import AuthGuard from "@/components/AuthGuard";
import ChatWindow from "@/components/ChatWindow";

export default function Home() {
  return (
    <AuthGuard>
      <ChatWindow />
    </AuthGuard>
  );
}
