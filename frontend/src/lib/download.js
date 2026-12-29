import api from "../api/client.js";

/** Fetch a protected file with the login token and hand it to the browser as a download. */
export async function downloadDocument(doc) {
  const { data } = await api.get(`/documents/${doc.id}/download`, { responseType: "blob" });
  const url = URL.createObjectURL(data);
  const a = document.createElement("a");
  a.href = url;
  a.download = doc.filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
