const uploadForm = document.getElementById("upload-form");
const fileInput = document.getElementById("file-input");
const uploadBtn = document.getElementById("upload-btn");
const uploadStatus = document.getElementById("upload-status");

const askForm = document.getElementById("ask-form");
const questionInput = document.getElementById("question-input");
const askBtn = document.getElementById("ask-btn");
const askStatus = document.getElementById("ask-status");
const answerBox = document.getElementById("answer-box");
const answerText = document.getElementById("answer-text");
const answerSources = document.getElementById("answer-sources");

function setStatus(el, text, kind) {
  el.textContent = text;
  el.className = kind ? "status " + kind : "status";
}

async function readError(response) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    return "Terjadi kesalahan pada server.";
  } catch (_) {
    return "Terjadi kesalahan pada server.";
  }
}

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!file) return;

  uploadBtn.disabled = true;
  uploadBtn.textContent = "Mengunggah...";
  setStatus(uploadStatus, "Mengunggah dan memproses PDF...", "loading");
  try {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch("/api/upload", { method: "POST", body: form });
    if (!response.ok) throw new Error(await readError(response));
    const data = await response.json();
    setStatus(
      uploadStatus,
      `Siap: ${data.doc_name} (${data.pages} halaman, ${data.chunks} potongan).`,
      "ok"
    );
  } catch (error) {
    setStatus(uploadStatus, error.message || "Gagal mengunggah.", "error");
  } finally {
    uploadBtn.disabled = false;
    uploadBtn.textContent = "Unggah";
  }
});

askForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;

  answerBox.hidden = true;
  askBtn.disabled = true;
  askBtn.textContent = "Mencari...";
  setStatus(askStatus, "Mencari jawaban...", "loading");
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    if (!response.ok) throw new Error(await readError(response));
    const data = await response.json();
    answerText.textContent = data.answer;
    answerSources.textContent =
      data.sources && data.sources.length
        ? "Sumber: halaman " + data.sources.join(", ")
        : "";
    answerBox.hidden = false;
    setStatus(askStatus, "", "");
  } catch (error) {
    setStatus(askStatus, error.message || "Gagal mendapatkan jawaban.", "error");
  } finally {
    askBtn.disabled = false;
    askBtn.textContent = "Tanya";
  }
});
