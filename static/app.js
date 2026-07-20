const form = document.querySelector('#analysis-form');
const result = document.querySelector('#result');
const report = document.querySelector('#report');
const submitButton = form.querySelector('button[type="submit"]');
const analysisError = document.querySelector('#analysis-error');
const connectionType = document.querySelector('#connectionType');
const connectionHelp = document.querySelector('#connection-help');
const codexStatus = document.querySelector('#codex-status');
const mcpStatus = document.querySelector('#mcp-status');
const localStatus = document.querySelector('#local-status');
const recentJobs = document.querySelector('#recent-jobs');

const connectionDescriptions = {
  supervised_session: 'Usa una sesión ya iniciada y visible, siempre bajo tu supervisión.',
  public_url: 'Lee únicamente el contenido disponible públicamente en ese enlace.',
  official_api: 'Usa un conector autorizado; las credenciales permanecen fuera del informe.',
  exported_data: 'Procesa datos que exportaste legalmente desde la plataforma.',
};

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function percentage(value) {
  return `${Number(value || 0).toLocaleString('es-ES', { maximumFractionDigits: 1 })}%`;
}

function renderStatus(job) {
  result.hidden = false;
  const isError = job.status === 'Error';
  const isLoading = ['Pendiente', 'En cola', 'En cola (local)', 'Capturando contenido',
    'Analizando con proveedor local', 'Analizando con Codex'].includes(job.status);
  result.className = `result ${isError ? 'error' : isLoading ? 'loading' : 'success'}`;

  const copy = element('div');
  const title = element('h2', '', job.status);
  const provider = job.provider || job.codex;
  if (provider) {
    const badge = element('span', `provider-badge ${provider.name === 'ollama' ? 'local' : 'codex'}`,
      provider.model || provider.runtime || provider.name || '');
    title.append(' ', badge);
  }
  copy.append(
    element('span', 'eyebrow', `SOLICITUD ${job.id}`),
    title,
    element('p', '', job.error || `${job.source_label} · ${(job.analysis_labels || [job.request_label]).join(', ')}. ${job.handoff || ''}`),
  );

  if (isLoading) {
    const spinner = element('span', 'spinner');
    result.replaceChildren(copy, spinner);
  } else {
    const marker = element('span', 'check', isError ? '!' : '✓');
    if (isError && job.error) {
      const detail = element('div', 'error-detail', job.error);
      copy.append(detail);
    }
    result.replaceChildren(copy, marker);
  }
}

function addListSection(title, values) {
  if (!Array.isArray(values) || !values.length) return null;
  const section = element('div', 'report-section');
  section.append(element('h3', '', title));
  const list = element('ul');
  values.forEach((value) => list.append(element('li', '', typeof value === 'string' ? value : JSON.stringify(value))));
  section.append(list);
  return section;
}

function renderFactCheck(factCheck) {
  if (!factCheck?.performed) return null;
  const labels = {
    supported: 'Respaldada',
    contradicted: 'Contradicha',
    mixed: 'Evidencia mixta',
    unverified: 'No verificada',
    not_verifiable: 'No verificable',
  };
  const section = element('div', 'report-section fact-check-section');
  section.append(
    element('h3', '', 'Verificación de información'),
    element('p', 'report-note', factCheck.methodology || ''),
  );
  const list = element('div', 'claim-list');
  (factCheck.claims || []).forEach((claim) => {
    const card = element('article', 'claim-card');
    const head = element('div', 'claim-head');
    head.append(
      element('h4', '', claim.claim),
      element('span', `verdict ${claim.verdict || 'unverified'}`, labels[claim.verdict] || 'No verificada'),
    );
    const rawConfidence = Number(claim.confidence || 0);
    const confidence = rawConfidence > 0 && rawConfidence <= 1 ? rawConfidence * 100 : rawConfidence;
    card.append(head, element('p', '', `${claim.explanation || ''} Confianza: ${confidence.toLocaleString('es-ES', { maximumFractionDigits: 1 })}%.`));
    const links = element('div', 'source-links');
    (claim.sources || []).forEach((source) => {
      try {
        const url = new URL(source.url);
        if (!['http:', 'https:'].includes(url.protocol)) return;
        const link = element('a', '', source.publisher || source.title || url.hostname);
        link.href = url.href;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        links.append(link);
      } catch {
        // Omitir URLs inválidas en vez de convertirlas en enlaces inseguros.
      }
    });
    card.append(links);
    list.append(card);
  });
  section.append(list);
  if (factCheck.caveats?.length) {
    const caveats = element('ul');
    factCheck.caveats.forEach((text) => caveats.append(element('li', '', text)));
    section.append(caveats);
  }
  return section;
}

function renderEvidence(snapshot, provenance) {
  if (!snapshot?.publication) return null;
  const details = element('details', 'report-section evidence-section');
  details.append(element('summary', '', 'Evidencia textual extraída'));
  const coverage = provenance?.coverage_percentage == null ? '—' : percentage(provenance.coverage_percentage);
  details.append(element(
    'p',
    'report-note',
    `Método: ${snapshot.sampling_method || 'no indicado'} · Comentarios: ${snapshot.comments?.length || 0}/${snapshot.available_comments ?? '—'} · Cobertura: ${coverage}`,
  ));
  details.append(element('h4', '', `Descripción ${snapshot.publication.is_complete ? 'completa' : 'incompleta'}`));
  details.append(element('pre', 'raw-text', snapshot.publication.raw_text || ''));
  const comments = element('div', 'evidence-comments');
  (snapshot.comments || []).forEach((comment) => {
    const item = element('article', 'evidence-comment');
    item.append(
      element('b', '', `#${comment.index} · ${comment.author_role || 'unknown'}${comment.is_complete ? '' : ' · truncado'}`),
      element('pre', 'raw-text', comment.raw_text || ''),
    );
    comments.append(item);
  });
  details.append(comments);
  return details;
}

function renderReport(job) {
  const data = job.result;
  if (!data) return;
  const header = element('div', 'report-heading');
  header.append(
    element('span', 'eyebrow', `INFORME · ${(job.report_producer || 'CODEX').toUpperCase()}`),
    element('h2', '', (job.analysis_labels || [job.request_label]).join(' + ')),
    element('p', 'report-summary', data.summary || 'Informe completado.'),
  );

  const sentiment = element('div', 'report-section');
  sentiment.append(element('h3', '', 'Sentimiento de la muestra'));
  const sentimentGrid = element('div', 'stat-grid');
  [['Positivo', data.sentiment?.positive], ['Neutral', data.sentiment?.neutral], ['Negativo', data.sentiment?.negative]]
    .forEach(([label, entry]) => {
      const card = element('div', 'stat-card');
      card.append(element('span', '', label), element('strong', '', percentage(entry?.percentage)), element('small', '', `${entry?.count || 0} comentarios`));
      sentimentGrid.append(card);
    });
  sentiment.append(sentimentGrid, element('p', 'report-note', data.sentiment?.interpretation || ''));

  const metrics = element('div', 'report-section');
  metrics.append(element('h3', '', 'Cobertura visible'));
  const metricGrid = element('div', 'metric-row');
  [['Reacciones', data.metrics?.reactions], ['Comentarios', data.metrics?.comments], ['Compartidos', data.metrics?.shares], ['Muestra', data.sample?.visible_comments_analyzed]]
    .forEach(([label, value]) => {
      const card = element('div', 'metric-item');
      card.append(element('strong', '', value ?? '—'), element('span', '', label));
      metricGrid.append(card);
    });
  metrics.append(metricGrid, element('p', 'report-note', data.sample?.sampling_note || ''));

  const themes = element('div', 'report-section');
  themes.append(element('h3', '', 'Temas recurrentes'));
  const themeList = element('div', 'theme-list');
  (data.themes || []).forEach((theme) => {
    const item = element('div', 'theme-item');
    item.append(
      element('strong', '', theme.name),
      element('span', 'theme-value', `${theme.mentions ?? 0} menciones${theme.percentage == null ? '' : ` · ${percentage(theme.percentage)}`}`),
      element('p', '', theme.explanation || ''),
    );
    themeList.append(item);
  });
  themes.append(themeList);

  const limitations = element('details', 'limitations');
  limitations.append(element('summary', '', 'Contexto, metodología y limitaciones'));
  limitations.append(element('p', '', data.publication_context || ''));
  const limitationList = element('ul');
  (data.limitations || []).forEach((text) => limitationList.append(element('li', '', text)));
  limitations.append(limitationList);

  const sections = [
    header,
    renderEvidence(job.snapshot, job.provenance),
    sentiment,
    metrics,
    themes,
    renderFactCheck(data.fact_check),
    addListSection('Riesgos detectados', data.risks),
    addListSection('Recomendaciones', data.recommendations),
    limitations,
  ].filter(Boolean);
  report.replaceChildren(...sections);
  report.hidden = false;
}

async function pollJob(jobId) {
  for (;;) {
    const response = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`, { cache: 'no-store' });
    const job = await response.json();
    if (!response.ok) throw new Error(job.error || 'No se pudo consultar la solicitud.');
    renderStatus(job);
    if (job.status === 'Completado') {
      renderReport(job);
      await loadRecentJobs();
      return;
    }
    if (job.status === 'Error') return;
    if (job.status === 'Pendiente') return;
    await new Promise((resolve) => window.setTimeout(resolve, 1500));
  }
}

function setRuntimeStatus(node, available, onlineText, offlineText) {
  node.classList.toggle('offline', !available);
  node.lastChild.textContent = available ? ` ${onlineText}` : ` ${offlineText}`;
}

async function loadSystemStatus() {
  try {
    const response = await fetch('/api/system-status', { cache: 'no-store' });
    const data = await response.json();
    setRuntimeStatus(codexStatus, data.codex.available, 'Codex conectado', 'Codex no disponible');
    setRuntimeStatus(mcpStatus, data.mcp.available, 'MCP preparado', 'MCP no disponible');
    if (localStatus) {
      setRuntimeStatus(localStatus, data.local?.available, 'Local activo', 'Local no disponible');
    }
  } catch {
    setRuntimeStatus(codexStatus, false, '', 'Codex no disponible');
    setRuntimeStatus(mcpStatus, false, '', 'MCP no disponible');
    if (localStatus) setRuntimeStatus(localStatus, false, '', 'Local no disponible');
  }
}

async function loadRecentJobs() {
  try {
    const response = await fetch('/api/jobs', { cache: 'no-store' });
    const data = await response.json();
    const jobs = data.jobs || [];
    if (!jobs.length) {
      recentJobs.replaceChildren(element('p', 'empty', 'Todavía no hay solicitudes.'));
      return;
    }
    recentJobs.replaceChildren(...jobs.slice(0, 5).map((job) => {
      const link = element('a', 'recent-item');
      link.href = `/?job=${encodeURIComponent(job.id)}`;
      const provider = job.provider || job.codex;
      const providerLabel = provider ? ` (${provider.model || provider.runtime || ''})` : '';
      link.append(
        element('b', '', `${job.source_label} · ${job.status}${providerLabel}`),
        element('span', '', (job.analysis_labels || [job.request_label]).join(', ')),
      );
      return link;
    }));
  } catch {
    recentJobs.replaceChildren(element('p', 'empty', 'No se pudo consultar el historial.'));
  }
}

connectionType.addEventListener('change', () => {
  connectionHelp.textContent = connectionDescriptions[connectionType.value] || 'No se solicitan credenciales.';
});

document.querySelector('#refresh-jobs').addEventListener('click', loadRecentJobs);

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const selectedAnalyses = [...form.querySelectorAll('input[name="analysisTypes"]:checked')].map((input) => input.value);
  analysisError.hidden = selectedAnalyses.length > 0;
  if (!form.reportValidity() || !selectedAnalyses.length) return;

  const formData = new FormData(form);
  const payload = Object.fromEntries(formData);
  payload.analysisTypes = selectedAnalyses;
  delete payload.requestType;
  submitButton.disabled = true;
  submitButton.textContent = 'Iniciando…';
  result.hidden = true;
  report.hidden = true;
  try {
    const response = await fetch('/api/jobs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const job = await response.json();
    if (!response.ok) throw new Error(job.error || 'No se pudo crear la solicitud.');
    renderStatus(job);
    form.reset();
    connectionHelp.textContent = 'No se solicitan contraseñas, cookies ni tokens.';
    await loadRecentJobs();
    await pollJob(job.id);
  } catch (error) {
    result.className = 'result error';
    result.hidden = false;
    const msg = element('div');
    msg.append(
      element('h2', '', 'Error'),
      element('p', '', error.message),
    );
    result.replaceChildren(msg);
  } finally {
    submitButton.disabled = false;
    submitButton.innerHTML = 'Iniciar análisis <span>→</span>';
  }
});

loadSystemStatus();
loadRecentJobs();

const requestedJob = new URLSearchParams(window.location.search).get('job');
if (requestedJob) {
  pollJob(requestedJob).catch((error) => {
    result.className = 'result error';
    result.hidden = false;
    const msg = element('div');
    msg.append(
      element('h2', '', 'Error'),
      element('p', '', error.message),
    );
    result.replaceChildren(msg);
  });
}
