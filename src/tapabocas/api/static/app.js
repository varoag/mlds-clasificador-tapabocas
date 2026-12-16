(() => {
  const imageInput = document.getElementById('imageInput');
  const predictBtn = document.getElementById('predictBtn');
  const feedbackBtn = document.getElementById('feedbackBtn');
  const preview = document.getElementById('preview');
  const previewPlaceholder = document.getElementById('previewPlaceholder');
  const statusEl = document.getElementById('status');
  const feedbackStatusEl = document.getElementById('feedbackStatus');
  const resultEl = document.getElementById('result');
  const resultEmptyEl = document.getElementById('resultEmpty');
  const correctedLabelEl = document.getElementById('correctedLabel');
  const commentEl = document.getElementById('comment');

  let lastPrediction = null;

  function setStatus(el, message, type) {
    el.textContent = message || '';
    el.className = 'status' + (type ? ' ' + type : '');
  }

  function showPreview(file) {
    if (!file) {
      preview.src = '';
      preview.classList.add('hidden');
      previewPlaceholder.classList.remove('hidden');
      return;
    }
    const url = URL.createObjectURL(file);
    preview.src = url;
    preview.onload = () => URL.revokeObjectURL(url);
    preview.classList.remove('hidden');
    previewPlaceholder.classList.add('hidden');
  }

  function renderResult(data) {
    document.getElementById('resultLabel').textContent = data.label;
    document.getElementById('resultClassId').textContent = String(data.class_id);
    document.getElementById('resultScore').textContent = Number(data.score).toFixed(6);
    document.getElementById('resultScoreType').textContent = data.score_type;
    document.getElementById('resultModel').textContent = data.model_name;
    document.getElementById('resultRequestId').textContent = data.request_id;

    const badge = document.getElementById('resultLabel');
    badge.style.background = data.label === 'WithMask' ? '#ecfeff' : '#fff7ed';
    badge.style.color = data.label === 'WithMask' ? '#155e75' : '#9a3412';

    resultEmptyEl.classList.add('hidden');
    resultEl.classList.remove('hidden');
  }

  async function readError(response) {
    try {
      const data = await response.json();
      if (data && data.detail) return data.detail;
    } catch (_err) {
      // ignore JSON parse errors
    }
    return `Error HTTP ${response.status}`;
  }

  imageInput.addEventListener('change', () => {
    const file = imageInput.files && imageInput.files[0];
    showPreview(file || null);
    setStatus(statusEl, '', null);
  });

  predictBtn.addEventListener('click', async () => {
    const file = imageInput.files && imageInput.files[0];
    if (!file) {
      setStatus(statusEl, 'Selecciona una imagen antes de clasificar.', 'error');
      return;
    }

    predictBtn.disabled = true;
    feedbackBtn.disabled = true;
    setStatus(statusEl, 'Clasificando imagen...', null);
    setStatus(feedbackStatusEl, '', null);

    try {
      const form = new FormData();
      form.append('file', file);

      const response = await fetch('/predict', { method: 'POST', body: form });
      if (!response.ok) {
        throw new Error(await readError(response));
      }

      const data = await response.json();
      lastPrediction = data;
      renderResult(data);
      correctedLabelEl.value = data.label === 'WithMask' ? 'WithoutMask' : 'WithMask';
      feedbackBtn.disabled = false;
      setStatus(statusEl, 'Predicción completada.', 'ok');
    } catch (err) {
      lastPrediction = null;
      setStatus(statusEl, err.message || 'No se pudo clasificar la imagen.', 'error');
    } finally {
      predictBtn.disabled = false;
    }
  });

  feedbackBtn.addEventListener('click', async () => {
    if (!lastPrediction) {
      setStatus(feedbackStatusEl, 'Primero debes obtener una predicción.', 'error');
      return;
    }

    const payload = {
      request_id: lastPrediction.request_id,
      predicted_label: lastPrediction.label,
      corrected_label: correctedLabelEl.value,
      comment: commentEl.value.trim() || null,
    };

    feedbackBtn.disabled = true;
    setStatus(feedbackStatusEl, 'Enviando corrección...', null);

    try {
      const response = await fetch('/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      setStatus(feedbackStatusEl, 'Corrección registrada. Gracias.', 'ok');
      commentEl.value = '';
    } catch (err) {
      setStatus(feedbackStatusEl, err.message || 'No se pudo registrar la corrección.', 'error');
    } finally {
      feedbackBtn.disabled = false;
    }
  });
})();
