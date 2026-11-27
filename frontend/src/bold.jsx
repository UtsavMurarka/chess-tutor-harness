// The tutor writes Markdown like **this**. Draw those parts in bold; everything else stays plain text.
export function withBold(text) {
  return text.split("**").map((part, i) => (i % 2 ? <b key={i}>{part}</b> : part));
}
