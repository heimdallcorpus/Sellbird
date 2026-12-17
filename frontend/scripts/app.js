/* =========================================
   Ridgewood — Real Estate Walkthroughs
   Application logic (API-connected)
   ========================================= */

(function () {
  'use strict';

  // ---------- Config ----------
  const API_BASE = (window.__RIDGEWOOD_API_BASE || '').replace(/\/$/, '') || 'http://localhost:8000';
  const TOKEN_KEY = 'ridgewood:token';
  const USER_KEY = 'ridgewood:user';

  // ---------- State ----------
  const state = {
    token: localStorage.getItem(TOKEN_KEY),
    user: null,
    photos: [],            // { id, filename, url }
    listing: null,         // { id, name, purpose, style, music_bed, use_viral_audio }
    renderJob: null,       // { id, status, tier, output_url }
    tier: 'free',
  };

  if (state.token) {
    try { state.user = JSON.parse(localStorage.getItem(USER_KEY) || 'null'); } catch (e) {}
  }
  if (state.user) state.tier = state.user.tier || 'free';

  // ---------- Elements ----------
  const els = {
    btnLogin: document.getElementById('btn-login'),
    btnSignup: document.getElementById('btn-signup'),
    navUser: document.getElementById('nav-user'),
    navUserName: document.getElementById('nav-user-name'),
    btnLogout: document.getElementById('btn-logout'),
    authModal: document.getElementById('auth-modal'),
    paymentModal: document.getElementById('payment-modal'),
    dropZone: document.getElementById('drop-zone'),
    photoInput: document.getElementById('photo-input'),
    choosePhotosBtn: document.getElementById('choose-photos-btn'),
    photoGallery: document.getElementById('photo-gallery'),
    photoCount: document.getElementById('photo-count'),
    zillowUrl: document.getElementById('zillow-url'),
    importZillowBtn: document.getElementById('import-zillow-btn'),
    listingName: document.getElementById('listing-name'),
    listingPurpose: document.getElementById('listing-purpose'),
    styleOptions: document.getElementById('style-options'),
    musicBed: document.getElementById('music-bed'),
    voiceoverInput: document.getElementById('voiceover-input'),
    referenceVideoInput: document.getElementById('reference-video-input'),
    viralAudio: document.getElementById('viral-audio'),
    generatePreviewBtn: document.getElementById('generate-preview-btn'),
    previewFrame: document.getElementById('preview-frame'),
    previewActive: document.getElementById('preview-active'),
    previewEmpty: document.getElementById('preview-empty'),
    previewVideo: document.getElementById('preview-video'),
    previewStatus: document.getElementById('preview-status'),
    previewInfo: document.getElementById('preview-info'),
    previewRendering: document.getElementById('preview-rendering'),
    downloadPreviewBtn: document.getElementById('download-preview-btn'),
    regenerateBtn: document.getElementById('regenerate-btn'),
    unlockMasterBtn: document.getElementById('unlock-master-btn'),
    masterPayBtn: document.getElementById('master-pay-btn'),
    inquiryForm: document.getElementById('inq-inquiry-form'),
  };

  // ---------- Auth ----------
  function authHeaders() {
    return state.token ? { Authorization: `Bearer ${state.token}` } : {};
  }

  async function api(path, opts = {}) {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { 'Content-Type': 'application/json', ...authHeaders(), ...(opts.headers || {}) },
      ...opts,
    });
    if (res.status === 401) {
      logout();
      throw new Error('Session expired');
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || 'Request failed');
    }
    if (res.status === 204) return null;
    return res.json();
  }

  async function login(email, password) {
    const data = await api('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
    state.token = data.access_token;
    localStorage.setItem(TOKEN_KEY, data.access_token);
    const user = await api('/auth/me');
    state.user = user;
    localStorage.setItem(USER_KEY, JSON.stringify(user));
    state.tier = 'free';
    updateAuthUI();
    showToast('Logged in');
  }

  async function signup(name, email, password) {
    await api('/auth/register', { method: 'POST', body: JSON.stringify({ email, password, name }) });
    await login(email, password);
  }

  function logout() {
    state.token = null;
    state.user = null;
    state.tier = 'free';
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    updateAuthUI();
    showToast('Logged out');
  }

  function updateAuthUI() {
    const loggedIn = !!state.token;
    if (els.btnLogin) els.btnLogin.hidden = loggedIn;
    if (els.btnSignup) els.btnSignup.hidden = loggedIn;
    if (els.navUser) els.navUser.hidden = !loggedIn;
    if (els.navUserName && state.user) els.navUserName.textContent = state.user.name || state.user.email;
  }

  // ---------- Listings ----------
  async function loadListings() {
    try {
      const list = await api('/listings');
      if (list.length) {
        state.listing = list[0];
      } else {
        state.listing = await createListing();
      }
    } catch (e) {
      state.listing = await createListing();
    }
    renderGallery();
  }

  async function createListing() {
    const data = await api('/listings', {
      method: 'POST',
      body: JSON.stringify({ name: '', purpose: 'listing-page', style: 'slow-push', music_bed: 'ambient', use_viral_audio: false }),
    });
    state.listing = data;
    return data;
  }

  function updateListingField(field, value) {
    if (!state.listing) return;
    state.listing[field] = value;
  }

  // ---------- Photos ----------
  async function renderGallery() {
    els.photoGallery.innerHTML = '';
    if (!state.listing) {
      els.photoCount.textContent = '0/10';
      return;
    }
    const photos = await api(`/listings/${state.listing.id}/photos`);
    state.photos = photos;
    els.photoCount.textContent = `${photos.length}/10`;
    photos.forEach(p => {
      const item = document.createElement('div');
      item.className = 'photo-item';
      item.innerHTML = `
        <img src="${p.url}" alt="${p.filename}" loading="lazy" />
        <button aria-label="Remove ${p.filename}">&times;</button>
      `;
      item.querySelector('button').addEventListener('click', () => deletePhoto(p.id));
      els.photoGallery.appendChild(item);
    });
    updateGenerateBtn();
    if (photos.length && !state.renderJob) {
      updateHeroPhone(photos[0].url);
    }
  }

  async function addPhotoFile(file) {
    if (state.photos.length >= 10) { showToast('Maximum 10 photos'); return; }
    const form = new FormData();
    form.append('files', file);
    const res = await fetch(`${API_BASE}/listings/${state.listing.id}/photos`, {
      headers: authHeaders(),
      body: form,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      showToast(err.detail || 'Upload failed');
      return;
    }
    await renderGallery();
    updateHeroPhone(state.photos[0].url);
  }

  async function deletePhoto(photoId) {
    await api(`/listings/photos/${photoId}`, { method: 'DELETE' });
    await renderGallery();
  }

  function updateGenerateBtn() {
    const ready = state.photos.length >= 3;
    els.generatePreviewBtn.disabled = !ready;
    if (!ready) {
      els.generatePreviewBtn.textContent = `Add ${3 - state.photos.length} more photo(s) to enable preview`;
    } else {
      els.generatePreviewBtn.textContent = 'Generate free preview';
    }
  }

  // ---------- Drag & drop ----------
  ['dragenter', 'dragover'].forEach(evt => {
    els.dropZone.addEventListener(evt, (e) => { e.preventDefault(); els.dropZone.classList.add('drag-over'); });
  });
  ['dragleave', 'drop'].forEach(evt => {
    els.dropZone.addEventListener(evt, (e) => { e.preventDefault(); els.dropZone.classList.remove('drag-over'); });
  });
  els.dropZone.addEventListener('drop', (e) => {
    Array.from(e.dataTransfer.files).filter(f => f.type.startsWith('image/')).forEach(addPhotoFile);
  });
  els.choosePhotosBtn.addEventListener('click', () => els.photoInput.click());
  els.photoInput.addEventListener('change', (e) => {
    Array.from(e.target.files).forEach(addPhotoFile);
    e.target.value = '';
  });

  // ---------- Listing details ----------
  els.listingName.addEventListener('input', (e) => {
    updateListingField('name', e.target.value);
    if (state.listing) api(`/listings/${state.listing.id}`, { method: 'PATCH', body: JSON.stringify({ name: e.target.value }) }).catch(() => {});
  });
  els.listingPurpose.addEventListener('change', (e) => updateListingField('purpose', e.target.value));

  els.styleOptions.addEventListener('click', (e) => {
    if (!e.target.matches('.style-chip')) return;
    Array.from(els.styleOptions.children).forEach(c => c.classList.remove('active'));
    e.target.classList.add('active');
    updateListingField('style', e.target.dataset.style);
  });

  els.musicBed.addEventListener('change', (e) => updateListingField('music_bed', e.target.value));
  els.viralAudio.addEventListener('change', (e) => updateListingField('use_viral_audio', e.target.checked));

  els.voiceoverInput.addEventListener('change', (e) => { /* stored on listing if needed */ });
  els.referenceVideoInput.addEventListener('change', (e) => { /* stored on listing if needed */ });

  // ---------- Zillow import (simulated frontend) ----------
  els.importZillowBtn.addEventListener('click', async () => {
    const url = els.zillowUrl.value.trim();
    if (!url) { showToast('Paste a Zillow listing URL first'); return; }
    if (!url.includes('zillow.com')) { showToast('That doesn’t look like a Zillow URL'); return; }
    const btn = els.importZillowBtn;
    const original = btn.textContent;
    btn.textContent = 'Importing…';
    btn.disabled = true;
    await new Promise(r => setTimeout(r, 1500));
    // Simulate adding 5 photos via API
    const demoPhotos = [
      'https://images.unsplash.com/photo-1568605114967-8130f3a36994?w=800&q=80',
      'https://images.unsplash.com/photo-1600596542815-5ad47c22a6f2?w=800&q=80',
      'https://images.unsplash.com/photo-1600566753217-17bc0c0db9b2?w=800&q=80',
      'https://images.unsplash.com/photo-1600210492483-6ec9c8210337?w=800&q=80',
      'https://images.unsplash.com/photo-1600047506809-791fe44f5018?w=800&q=80',
    ];
    for (const src of demoPhotos) {
      // create a blob from URL then upload
      try {
        const resp = await fetch(src);
        const blob = await resp.blob();
        const file = new File([blob], `zillow-photo-${demoPhotos.indexOf(src) + 1}.jpg`, { type: 'image/jpeg' });
        await addPhotoFile(file);
      } catch (err) { /* ignore individual failures */ }
    }
    btn.textContent = original;
    btn.disabled = false;
    showToast('Imported photos from Zillow listing');
  });

  // ---------- Render ----------
  async function generatePreview() {
    if (state.photos.length < 3) return;
    if (!state.token) { showToast('Log in to generate a preview'); app.openAuth(); return; }

    const btn = els.generatePreviewBtn;
    const original = btn.textContent;
    btn.textContent = 'Rendering walkthrough…';
    btn.disabled = true;
    els.previewRendering.hidden = false;
    els.previewStatus.textContent = 'Creating render job…';

    try {
      const job = await api('/render', {
        method: 'POST',
        body: JSON.stringify({ listing_id: state.listing.id, tier: 'free' }),
      });
      state.renderJob = job;
      pollRender(job.id);
    } catch (err) {
      showToast(err.message);
      btn.textContent = original;
      btn.disabled = false;
      els.previewRendering.hidden = true;
    }
  }

  async function pollRender(jobId) {
    let attempts = 0;
    const maxAttempts = 60; // ~60 seconds at 1s interval
    const timer = setInterval(async () => {
      attempts++;
      try {
        const job = await api(`/render/${jobId}`);
        state.renderJob = job;
        if (job.status === 'done') {
          clearInterval(timer);
          showPreview(job.output_url);
          btnEnabled();
          els.previewRendering.hidden = true;
          els.previewStatus.textContent = 'Preview ready — free, watermarked, 720p';
          showToast('Walkthrough preview generated');
        } else if (job.status === 'failed') {
          clearInterval(timer);
          els.previewRendering.hidden = true;
          els.previewStatus.textContent = 'Render failed: ' + (job.error || 'unknown');
          btnEnabled();
          showToast('Render failed');
        }
      } catch (e) {
        if (attempts >= maxAttempts) {
          clearInterval(timer);
          els.previewRendering.hidden = true;
          btnEnabled();
          showToast('Polling timed out');
        }
      }
    }, 1000);
  }

  function btnEnabled() {
    const btn = els.generatePreviewBtn;
    btn.textContent = 'Generate free preview';
    btn.disabled = state.photos.length < 3;
  }

  function showPreview(videoUrl) {
    els.previewEmpty.hidden = true;
    els.previewActive.hidden = false;
    els.previewInfo.hidden = false;
    els.previewVideo.src = videoUrl;
    els.previewVideo.load();
    els.downloadPreviewBtn.hidden = false;
    els.downloadPreviewBtn.onclick = () => {
      const a = document.createElement('a');
      a.href = videoUrl;
      a.download = `ridgewood-preview.mp4`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      showToast('Downloaded preview');
    };
    updateHeroPhone(videoUrl);
    const wm = document.getElementById('preview-watermark');
    if (wm) wm.textContent = state.tier === 'free' ? 'RIDGEWOOD — FREE PREVIEW' : 'RIDGEWOOD — MASTER';
  }

  els.generatePreviewBtn.addEventListener('click', generatePreview);
  els.regenerateBtn.addEventListener('click', generatePreview);

  // ---------- Payment ----------
  function openPayment() {
    if (!state.token) { showToast('Log in to purchase'); app.openAuth(); return; }
    els.paymentModal.hidden = false;
  }
  function closePayment() { els.paymentModal.hidden = true; }

  async function pay() {
    const name = document.getElementById('pay-listing-name').value.trim();
    const email = document.getElementById('pay-email').value.trim();
    if (!name || !email) { showToast('Fill in listing name and email'); return; }

    try {
      const result = await api('/payments', {
        method: 'POST',
        body: JSON.stringify({ listing_id: state.listing.id, amount_ngn: 10000 }),
      });
      state.tier = 'master';
      closePayment();
      showToast(`Payment received. Master for "${escapeHtml(name)}" unlocked.`);
      // Regenerate at master tier
      if (state.renderJob) {
        const job = await api('/render', { method: 'POST', body: JSON.stringify({ listing_id: state.listing.id, tier: 'master' }) });
        state.renderJob = job;
        pollRender(job.id);
      }
    } catch (err) {
      showToast(err.message);
    }
  }

  // ---------- Inquiry ----------
  if (els.inquiryForm) {
    els.inquiryForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = els.inquiryForm.querySelector('button[type="submit"]');
      const original = btn.textContent;
      btn.textContent = 'Sending…';
      btn.disabled = true;
      try {
        await api('/inquiry', {
          method: 'POST',
          body: JSON.stringify({
            name: document.getElementById('inq-name').value,
            business: document.getElementById('inq-business').value,
            email: document.getElementById('inq-email').value,
            phone: document.getElementById('inq-phone').value,
            problem: document.getElementById('inq-problem').value,
            solution: document.getElementById('inq-solution').value,
            volume: document.getElementById('inq-volume').value,
          }),
        });
        const msg = document.getElementById('inq-message');
        msg.hidden = false;
        msg.className = 'form-message success';
        msg.textContent = 'Inquiry sent. Ridgewood will reply within one business day.';
        els.inquiryForm.reset();
      } catch (err) {
        const msg = document.getElementById('inq-message');
        msg.hidden = false;
        msg.className = 'form-message error';
        msg.textContent = err.message;
      } finally {
        btn.textContent = original;
        btn.disabled = false;
      }
    });
  }

  // ---------- Auth modal ----------
  function openAuth() { els.authModal.hidden = false; }
  function closeAuth() { els.authModal.hidden = true; }

  window.app = { openAuth, closeAuth, openPayment, closePayment, login, signup, logout };

  // Login/submit handlers
  document.getElementById('login-email').addEventListener('keypress', (e) => { if (e.key === 'Enter') document.getElementById('login-password').focus(); });
  document.getElementById('login-password').addEventListener('keypress', (e) => { if (e.key === 'Enter') app.loginFromForm(); });
  window.app.loginFromForm = async () => {
    const email = document.getElementById('login-email').value;
    const pass = document.getElementById('login-password').value;
    try { await login(email, pass); closeAuth(); } catch (err) {
      const m = document.getElementById('auth-login-msg');
      m.hidden = false; m.textContent = err.message;
    }
  };
  window.app.login = async () => { await app.loginFromForm(); closeAuth(); };
  window.app.signup = async () => {
    try {
      await signup(
        document.getElementById('signup-name').value,
        document.getElementById('signup-email').value,
        document.getElementById('signup-password').value
      );
      closeAuth();
    } catch (err) {
      const m = document.getElementById('auth-signup-msg');
      m.hidden = false; m.textContent = err.message;
    }
  };

  if (els.btnLogout) els.btnLogout.addEventListener('click', logout);

  // Auth tab switching
  document.querySelectorAll('.auth-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.auth-tab').forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      document.getElementById('auth-login').hidden = tab.dataset.tab !== 'login';
      document.getElementById('auth-signup').hidden = tab.dataset.tab !== 'signup';
    });
  });

  // ---------- Hero phone ----------
  function updateHeroPhone(src) {
    if (!els.heroPhoneImg || !els.heroPhonePlaceholder) return;
    els.heroPhonePlaceholder.hidden = true;
    els.heroPhoneImg.hidden = false;
    els.heroPhoneImg.src = src;
  }

  // ---------- Toast ----------
  const toastEl = document.createElement('div');
  toastEl.style.cssText = `
    position: fixed; bottom: 1.5rem; left: 50%; transform: translateX(-50%) translateY(100px);
    background: var(--ink); color: var(--paper); padding: 0.75rem 1.25rem;
    border-radius: var(--radius-sm); font-size: 0.875rem; font-weight: 500;
    box-shadow: var(--shadow-lg); z-index: 1000; transition: transform 0.2s;
    opacity: 0;
  `;
  document.body.appendChild(toastEl);
  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.style.opacity = '1';
    toastEl.style.transform = 'translateX(-50%) translateY(0)';
    setTimeout(() => {
      toastEl.style.opacity = '0';
      toastEl.style.transform = 'translateX(-50%) translateY(100px)';
    }, 2500);
  }

  function escapeHtml(str) {
    const d = document.createElement('div');
    d.textContent = str;
    return d.innerHTML;
  }

  // ---------- Navbar scroll + mobile ----------
  const navbar = document.getElementById('navbar');
  let lastScroll = 0;
  window.addEventListener('scroll', () => {
    const sc = window.scrollY;
    if (sc > 100 && sc > lastScroll) navbar.style.transform = 'translateY(-100%)';
    else navbar.style.transform = 'translateY(0)';
    lastScroll = sc;
  });
  navbar.style.transition = 'transform 0.2s';

  const navToggle = document.querySelector('.nav-toggle');
  const navLinks = document.querySelector('.nav-links');
  if (navToggle && navLinks) {
    navToggle.addEventListener('click', () => {
      const open = navLinks.classList.toggle('open');
      navToggle.setAttribute('aria-expanded', open);
    });
    navLinks.querySelectorAll('a').forEach(a => {
      a.addEventListener('click', () => {
        navLinks.classList.remove('open');
        navToggle.setAttribute('aria-expanded', 'false');
      });
    });
  }

  // ---------- Init ----------
  updateAuthUI();
  loadListings();
  console.log('[Ridgewood] App initialized. API:', API_BASE, 'Token:', !!state.token);
})();
