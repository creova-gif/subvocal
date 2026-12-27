import Console from "./Console";

export default function Page() {
  return (
    <main>
      <h1>SUBVOCAL — Field Console</h1>
      <p className="meta">
        Open a capture session, close it with hashed signal windows, run a
        decode, mint a proof link. Raw frames never leave the client — only
        their SHA-256.
      </p>
      <Console />
    </main>
  );
}
