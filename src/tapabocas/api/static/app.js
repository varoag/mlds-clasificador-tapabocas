(() => {
  const MAX_UPLOAD_MB = 5;
  const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024;
  const ALLOWED_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp', 'image/bmp', 'image/jpg']);

  const imageInput = document.getElementById('imageInput');
  const dropZone = document.getElementById('dropZone');
  const predictBtn = document.getElementById('predictBtn');
  const clearBtn = document.getElementById('clearBtn');
  const feedbackBtn = document.getElementById('feedbackBtn');
  const copyRequestIdBtn = document.getElementById('copyRequestIdBtn');
  const preview = document.getElementById('preview');
  const previewPlaceholder = document.getElementById('previewPlaceholder');
  const statusEl = document.getElementById('status');
  const feedbackStatusEl = document.getElementById('feedbackStatus');
  const resultEl = document.getElementById('result');
  const resultEmptyEl = document.getElementById('resultEmpty');
  const feedbackLockedEl = document.getElementById('feedbackLocked');
  const feedbackFormEl = document.getElementById('feedbackForm');
  const correctedLabelEl = document.getElementById('correctedLabel');
  const commentEl = document.getElementById('comment');
  const fileMetaEl = document.getElementById('fileMeta');
  const healthBadgeEl = document.getElementById('healthBadge');
  const healthTextEl = document.getElementById('healthText');

  const state = {
    file: null,
    previewUrl: null,
    prediction: null,
    loading: false,
  };

  function setStatus(el, message, type) {
    el.textContent = message || '';
    el.className = 'status' + (type ? ' ' + type : '');
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
  }

  function setHealth(status, text) {
    healthBadgeEl.className = 'health-badge ' + status;
    healthTextEl.textContent = text;
  }

  async function checkHealth() {
    try {
      const res = await fetch('/health');
      const data = await res.json();
      if (res.ok && data.model_loaded) {
        setHealth('health-ok', `Servicio listo (${data.model_name || 'modelo cargado'})`);
      } else {
        setHealth('health-error', 'Servicio degradado: modelo no disponible');
      }
    } catch (_err) {
      setHealth('health-error', 'No se pudo consultar /health');
    }
  }

  function clearPreviewUrl() {
    if (state.previewUrl) {
      URL.revokeObjectURL(state.previewUrl);
      state.previewUrl = null;
    }
  }

  function showPreview(file) {
    clearPreviewUrl();
    if (!file) {
      preview.removeAttribute('src');
      preview.classList.add('hidden');
      previewPlaceholder.classList.remove('hidden');
      return;
    }
    const url = URL.createObjectURL(file);
    state.previewUrl = url;
    preview.src = url;
    preview.classList.remove('hidden');
    previewPlaceholder.classList.add('hidden');
  }

  function updateFileMeta(file) {
    if (!file) {
      fileMetaEl.textContent = 'Ningún archivo seleccionado.';
      return;
    }
    fileMetaEl.textContent = `${file.name} (${formatBytes(file.size)})`;
  }

  function resetResult() {
    state.prediction = null;
    resultEl.classList.add('hidden');
    resultEmptyEl.classList.remove('hidden');
    document.getElementById('resultLabel').textContent = '-';
    document.getElementById('resultLabel').className = 'prediction-badge';
    document.getElementById('resultSummary').textContent = '-';
    document.getElementById('resultClassId').textContent = '-';
    document.getElementById('resultScore').textContent = '-';
    document.getElementById('resultScoreType').textContent = '-';
    document.getElementById('resultModel').textContent = '-';
    document.getElementById('resultImageSize').textContent = '-';
    document.getElementById('resultRequestId').textContent = '-';
    feedbackLockedEl.classList.remove('hidden');
    feedbackFormEl.classList.add('hidden');
    feedbackBtn.disabled = true;
    commentEl.value = '';
    setStatus(feedbackStatusEl, '', null);
  }

  function resetAll() {
    state.file = null;
    imageInput.value = '';
    showPreview(null);
    updateFileMeta(null);
    resetResult();
    setStatus(statusEl, '', null);
  }

  function validateFile(file) {
    if (!file) return 'Selecciona una imagen antes de clasificar.';
    const type = (file.type || '').toLowerCase();
    if (type && !ALLOWED_TYPES.has(type)) {
      return 'Formato no soportado. Usa JPG, PNG, WEBP o BMP.';
    }
    if (file.size <= 0) return 'El archivo seleccionado está vacío.';
    if (file.size > MAX_UPLOAD_BYTES) {
      return `La imagen supera el límite de ${MAX_UPLOAD_MB} MB (${formatBytes(file.size)}).`;
    }
    return null;
  }

  function setSelectedFile(file) {
    state.file = file || null;
    showPreview(state.file);
    updateFileMeta(state.file);
    resetResult();
    const err = state.file ? validateFile(state.file) : null;
    if (err) {
      setStatus(statusEl, err, 'error');
    } else if (state.file) {
      setStatus(statusEl, 'Imagen lista para clasificar.', 'info');
    } else {
      setStatus(statusEl, '', null);
    }
  }

  async function readError(response) {
    try {
      const data = await response.json();
      if (data && typeof data.detail === 'string') return data.detail;
    } catch (_err) {
      // ignore
    }
    return `Error HTTP ${response.status}. No se pudo completar la solicitud.`;
  }

  function renderPrediction(data) {
    const isMask = data.label === 'WithMask';
    const badge = document.getElementById('resultLabel');
    badge.textContent = data.label;
    badge.className = 'prediction-badge ' + (isMask ? 'mask' : 'nomask');

    document.getElementById('resultSummary').textContent = isMask
      ? 'El modelo estima que la persona usa tapabocas.'
      : 'El modelo estima que la persona no usa tapabocas.';
    document.getElementById('resultClassId').textContent = String(data.class_id);
    document.getElementById('resultScore').textContent = Number(data.score).toFixed(6);
    document.getElementById('resultScoreType').textContent = data.score_type || '-';
    document.getElementById('resultModel').textContent = data.model_name || '-';
    document.getElementById('resultImageSize').textContent = data.image_size ? `${data.image_size}x${data.image_size}` : '-';
    document.getElementById('resultRequestId').textContent = data.request_id || '-';

    resultEmptyEl.classList.add('hidden');
    resultEl.classList.remove('hidden');

    correctedLabelEl.value = isMask ? 'WithoutMask' : 'WithMask';
    feedbackLockedEl.classList.add('hidden');
    feedbackFormEl.classList.remove('hidden');
    feedbackBtn.disabled = false;
  }

  async function predict() {
    const file = state.file;
    const validationError = validateFile(file);
    if (validationError) {
      setStatus(statusEl, validationError, 'error');
      return;
    }

    state.loading = true;
    predictBtn.disabled = true;
    clearBtn.disabled = true;
    feedbackBtn.disabled = true;
    setStatus(statusEl, 'Clasificando imagen...', 'info');
    setStatus(feedbackStatusEl, '', null);

    try {
      const form = new FormData();
      form.append('file', file);
      const response = await fetch('/predict', { method: 'POST', body: form });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      const data = await response.json();
      state.prediction = data;
      renderPrediction(data);
      setStatus(statusEl, 'Predicción completada. Revisa el resultado abajo.', 'ok');
    } catch (err) {
      state.prediction = null;
      resetResult();
      setStatus(statusEl, err.message || 'No se pudo clasificar la imagen.', 'error');
    } finally {
      state.loading = false;
      predictBtn.disabled = false;
      clearBtn.disabled = false;
      if (state.prediction) feedbackBtn.disabled = false;
    }
  }

  async function submitFeedback() {
    if (!state.prediction) {
      setStatus(feedbackStatusEl, 'Primero debes obtener una predicción.', 'error');
      return;
    }

    const payload = {
      request_id: state.prediction.request_id,
      predicted_label: state.prediction.label,
      corrected_label: correctedLabelEl.value,
      comment: commentEl.value.trim() || null,
    };

    feedbackBtn.disabled = true;
    setStatus(feedbackStatusEl, 'Enviando corrección...', 'info');

    try {
      const response = await fetch('/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      setStatus(feedbackStatusEl, 'Corrección registrada. Gracias por la validación.', 'ok');
      commentEl.value = '';
    } catch (err) {
      setStatus(feedbackStatusEl, err.message || 'No se pudo registrar la corrección.', 'error');
    } finally {
      feedbackBtn.disabled = !state.prediction;
    }
  }

  async function copyRequestId() {
    const id = state.prediction && state.prediction.request_id;
    if (!id) return;
    try {
      await navigator.clipboard.writeText(id);
      setStatus(feedbackStatusEl, 'Request ID copiado al portapapeles.', 'ok');
    } catch (_err) {
      setStatus(feedbackStatusEl, `No se pudo copiar automáticamente. Request ID: ${id}`, 'info');
    }
  }

  // Events
  imageInput.addEventListener('change', () => {
    const file = imageInput.files && imageInput.files[0];
    setSelectedFile(file || null);
  });

  ['dragenter', 'dragover'].forEach((evt) => {
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.add('dragover');
    });
  });
  ['dragleave', 'drop'].forEach((evt) => {
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.remove('dragover');
    });
  });
  dropZone.addEventListener('drop', (e) => {
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) {
      // Asignar al input para mantener consistencia
      const dt = new DataTransfer();
      dt.items.add(file);
      imageInput.files = dt.files;
      setSelectedFile(file);
    }
  });

  // Permitir abrir selector con teclado cuando el dropzone tiene foco
  dropZone.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      const tag = (e.target && e.target.tagName) || '';
      if (tag.toLowerCase() !== 'input') {
        e.preventDefault();
        imageInput.click();
      }
    }
  });

  predictBtn.addEventListener('click', predict);
  clearBtn.addEventListener('click', resetAll);
  feedbackBtn.addEventListener('click', submitFeedback);
  copyRequestIdBtn.addEventListener('click', copyRequestId);

  // Init
  resetAll();
  checkHealth();
})();
