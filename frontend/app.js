// Legal Metrology Inspector Portal (DoCA, Govt. of India)
// Frontend Application Logic — FSSAI-inspired UI · 2026 Updated Rules Engine

import { LEGAL_METROLOGY_RULES_2026 } from './rules2026.js?v=5';
import { SAMPLE_PRODUCTS }            from './sampleData.js?v=5';
import { applyFullPageLanguage }      from './i18n.js?v=5';

class LegalMetrologyPortalApp {
  constructor() {
    this.currentStep    = 1;
    this.iterationCount = 1;
    this.sessionCount   = 0;
    this.currentPage    = 'inspection';
    this.uploadedFiles  = [];
    this.productData    = { name:'', category:'', batchId:'', qty:'', notes:'' };
    this.activeChecks   = null;
    this.evaluation     = null;
    this.apiBase        = 'http://localhost:8000';
    this.apiOnline      = false;
    this.isLoggedIn     = false;
    this.currentOfficer = { name: 'Sh. Rajesh Sharma', role: 'Senior Inspector · Delhi Central' };
    this.currentScanId  = null;
    this.historyItems   = [];
    this.lastBackendReport = null;

    this._bindElements();
    this._bindEvents();
    this._initAccessibilityAndI18n();
    this._checkBackendHealth();
    this._loadHistory();
  }

  /* ── Element refs ─────────────────────────────────────────── */
  _bindElements() {
    // Views
    this.viewLogin     = document.getElementById('view-login');
    this.viewWorkspace = document.getElementById('view-workspace');

    // Header
    this.officerChip   = document.getElementById('header-officer-chip');
    this.navBadge      = document.getElementById('nav-iteration-badge');
    this.navAttemptNum = document.getElementById('nav-attempt-num');
    this.statAttemptHero = document.getElementById('stat-attempt-hero');
    this.bcCurrentStep = document.getElementById('bc-current-step');

    // Login
    this.btnDemoLogin  = document.getElementById('btn-demo-login');
    this.loginForm     = document.getElementById('login-form');
    this.btnLogout     = document.getElementById('btn-logout');

    // Stepper
    this.stepNav   = [1,2,3].map(i => document.getElementById(`step-nav-${i}`));

    // Step containers
    this.step1 = document.getElementById('step-1-container');
    this.step2 = document.getElementById('step-2-container');
    this.step3 = document.getElementById('step-3-container');

    // Step 1
    this.dropzone      = document.getElementById('dropzone');
    this.fileInput     = document.getElementById('file-input');
    this.uploadAlert   = document.getElementById('upload-alert');
    this.uploadAlertTx = document.getElementById('upload-alert-text');
    this.filesWrap     = document.getElementById('selected-files-wrap');
    this.fileList      = document.getElementById('file-list');
    this.btnContinue   = document.getElementById('btn-continue-step1');

    // Step 2
    this.productForm = document.getElementById('product-form');
    this.pName       = document.getElementById('p-name');
    this.pCat        = document.getElementById('p-category');
    this.pBatch      = document.getElementById('p-batch');
    this.pQty        = document.getElementById('p-qty');
    this.pNotes      = document.getElementById('p-notes');
    this.pShape      = document.getElementById('p-shape');
    this.pWidth      = document.getElementById('p-width');
    this.pHeight     = document.getElementById('p-height');
    this.pCircumf    = document.getElementById('p-circumference');
    this.pImported   = document.getElementById('p-imported');
    this.pCurved     = document.getElementById('p-curved');
    this.btnSubmitVerify = document.getElementById('btn-submit-verify');
    this.btnBackS1   = document.getElementById('btn-back-s1');

    // API status & OCR Evidence
    this.apiStatusBadge   = document.getElementById('api-status-badge');
    this.apiStatusText    = document.getElementById('api-status-text');
    this.ocrEvidencePanel = document.getElementById('ocr-evidence-panel');
    this.ocrCalibNote     = document.getElementById('ocr-calibration-note');
    this.ocrEnginePill    = document.getElementById('ocr-engine-pill');
    this.ocrPreviewImg    = document.getElementById('ocr-preview-img');
    this.ocrBboxSvg       = document.getElementById('ocr-bbox-svg');
    this.ocrLegend        = document.getElementById('ocr-legend');
    this.ocrRawText       = document.getElementById('ocr-raw-text');
    this.saveStatusPill   = document.getElementById('save-status-pill');
    this.escalationTarget = document.getElementById('escalation-target');
    this.btnUploadHigher  = document.getElementById('btn-upload-higher');
    this.historyListWrap  = document.getElementById('history-list-wrap');
    this.sidebarHistoryCount = document.getElementById('sidebar-history-count');

    // Step 3
    this.resultBanner  = document.getElementById('result-banner');
    this.resultIcon    = document.getElementById('result-icon');
    this.resultHeading = document.getElementById('result-heading');
    this.resultDesc    = document.getElementById('result-desc');
    this.btnDlPass     = document.getElementById('btn-download-pass');
    this.failActionBar = document.getElementById('fail-action-bar');
    this.btnComplaint  = document.getElementById('btn-send-complaint');
    this.btnIgnore     = document.getElementById('btn-ignore');
    this.btnPrintFail  = document.getElementById('btn-print-fail');
    this.inlineToast   = document.getElementById('inline-toast');
    this.btnReverify   = document.getElementById('btn-reverify');
    this.violationsWrap= document.getElementById('violations-wrap');
    this.violationsList= document.getElementById('violations-list');
    this.passedList    = document.getElementById('passed-list');
    this.resultColumns = document.getElementById('result-columns');

    // Report fields
    this.repCaseNum     = document.getElementById('rep-case-num');
    this.repDate        = document.getElementById('rep-date');
    this.repName        = document.getElementById('rep-name');
    this.repCategory    = document.getElementById('rep-category');
    this.repBatch       = document.getElementById('rep-batch');
    this.repQty         = document.getElementById('rep-qty');
    this.repScore       = document.getElementById('rep-score');
    this.repAttempt     = document.getElementById('rep-attempt');
    this.repNotes       = document.getElementById('rep-notes');
    this.repStatus      = document.getElementById('rep-status');
    this.repVerdict     = document.getElementById('rep-verdict-banner');
    this.repEvidenceImg = document.getElementById('rep-evidence-img');
    this.repEvidenceName= document.getElementById('rep-evidence-filename');

    // Gazette modal
    this.modalGazette   = document.getElementById('modal-gazette');
    this.btnOpenGazette = document.getElementById('btn-open-gazette');
    this.btnCloseGazette= document.getElementById('btn-close-gazette');

    // Sidebar & Drawer
    this.sidebarSessionCount = document.getElementById('sidebar-session-count');
    this.subVerification     = document.getElementById('sub-verification');
    this.navItemVerify       = document.getElementById('nav-item-verification');

    this.fssaiDrawer   = document.getElementById('fssai-sidebar-drawer');
    this.fssaiOverlay  = document.getElementById('fssai-sidebar-overlay');
    this.btnToggleSb   = document.getElementById('btn-toggle-sidebar');
    this.btnCloseSb    = document.getElementById('btn-close-sidebar');

    // Modals
    this.modalAbout      = document.getElementById('modal-about-us');
    this.btnCloseAbout   = document.getElementById('btn-close-about-us');
    this.modalContact    = document.getElementById('modal-contact-us');
    this.btnCloseContact = document.getElementById('btn-close-contact-us');
  }

  /* ── Event bindings ───────────────────────────────────────── */
  _bindEvents() {
    // Drawer open / close
    const openDrawer = () => {
      this.fssaiDrawer?.classList.add('open');
      this.fssaiOverlay?.classList.add('open');
    };
    const closeDrawer = () => {
      this.fssaiDrawer?.classList.remove('open');
      this.fssaiOverlay?.classList.remove('open');
    };
    this.btnToggleSb?.addEventListener('click', openDrawer);
    this.btnCloseSb?.addEventListener('click', closeDrawer);
    this.fssaiOverlay?.addEventListener('click', closeDrawer);

    // About Us modal
    const openAbout = () => {
      closeDrawer();
      if (this.modalAbout) this.modalAbout.style.display = 'flex';
    };
    const closeAbout = () => {
      if (this.modalAbout) this.modalAbout.style.display = 'none';
    };
    document.getElementById('nav-link-about')?.addEventListener('click', openAbout);
    document.getElementById('drawer-link-about')?.addEventListener('click', openAbout);
    document.getElementById('drawer-btn-read-about')?.addEventListener('click', openAbout);
    this.btnCloseAbout?.addEventListener('click', closeAbout);
    this.modalAbout?.addEventListener('click', e => { if (e.target === this.modalAbout) closeAbout(); });

    // Contact Us modal
    const openContact = () => {
      closeDrawer();
      if (this.modalContact) this.modalContact.style.display = 'flex';
    };
    const closeContact = () => {
      if (this.modalContact) this.modalContact.style.display = 'none';
    };
    document.getElementById('nav-link-contact')?.addEventListener('click', openContact);
    document.getElementById('drawer-link-contact')?.addEventListener('click', openContact);
    document.getElementById('drawer-btn-open-contact')?.addEventListener('click', openContact);
    this.btnCloseContact?.addEventListener('click', closeContact);
    this.modalContact?.addEventListener('click', e => { if (e.target === this.modalContact) closeContact(); });

    // Rules / Gazette
    document.getElementById('nav-link-rules')?.addEventListener('click', () => {
      this.modalGazette.style.display = 'flex';
    });
    document.getElementById('drawer-link-gazette')?.addEventListener('click', () => {
      closeDrawer();
      this.modalGazette.style.display = 'flex';
    });

    // Home links — always navigates back to the Home page and scrolls to top
    const goHome = () => {
      closeDrawer();
      this.viewLogin.style.display = 'block';
      this.viewWorkspace.style.display = 'none';
      const notice = document.getElementById('login-history-notice');
      if (notice) notice.style.display = 'none';
      document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
      document.getElementById('nav-link-home')?.classList.add('active');
      window.scrollTo({ top: 0, behavior: 'smooth' });
    };
    document.getElementById('nav-link-home')?.addEventListener('click', goHome);
    document.getElementById('drawer-link-home')?.addEventListener('click', goHome);

    // Inspector History links — ONLY accessible when logged in
    const goHistory = () => {
      closeDrawer();
      if (!this.isLoggedIn) {
        goHome();
        const notice = document.getElementById('login-history-notice');
        if (notice) notice.style.display = 'block';
        document.getElementById('officer-id')?.focus();
        return;
      }
      this.viewLogin.style.display = 'none';
      this.viewWorkspace.style.display = 'block';
      this.showPage('history');
      document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
      document.getElementById('nav-link-history')?.classList.add('active');
    };
    document.getElementById('nav-link-history')?.addEventListener('click', goHistory);
    document.getElementById('drawer-link-history')?.addEventListener('click', goHistory);
    document.getElementById('home-card-history')?.addEventListener('click', goHistory);
    document.getElementById('btn-view-history-from-step3')?.addEventListener('click', goHistory);
    document.getElementById('btn-refresh-history')?.addEventListener('click', () => this._loadHistory());
    document.getElementById('btn-new-inspection-from-history')?.addEventListener('click', () => {
      this.showPage('inspection');
      this.goToStep(1);
    });

    // Auth (Strict Backend Verification — Only Authorized Inspectors)
    this.loginForm?.addEventListener('submit', async e => {
      e.preventDefault();
      const email    = document.getElementById('officer-id')?.value?.trim() || '';
      const password = document.getElementById('officer-pass')?.value || '';
      const zone     = document.getElementById('officer-zone')?.value?.trim() || '';
      const errBox   = document.getElementById('login-error-box');
      const submitBtn = document.getElementById('btn-login-submit');
      if (errBox) errBox.style.display = 'none';

      const origText = submitBtn ? submitBtn.textContent : '';
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = 'Verifying Credentials…';
      }

      try {
        const res = await fetch(`${this.apiBase}/api/v1/auth/login`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password, zone })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          throw new Error(data.detail || 'Invalid email or password.');
        }
        const insp = data.inspector;
        this._login(insp.full_name, insp.zone || zone, insp.email);
      } catch (err) {
        if (errBox) {
          errBox.textContent = err.message || 'Unable to verify credentials with backend.';
          errBox.style.display = 'block';
        }
      } finally {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = origText;
        }
      }
    });
    this.btnLogout?.addEventListener('click', () => this._logout());

    // New Inspector Registration Modal
    const modalReg = document.getElementById('modal-register');
    const openReg = () => {
      if (!modalReg) return;
      document.getElementById('reg-success-box').style.display = 'none';
      document.getElementById('reg-error-box').style.display = 'none';
      modalReg.style.display = 'flex';
    };
    const closeReg = () => { if (modalReg) modalReg.style.display = 'none'; };
    document.getElementById('btn-open-register')?.addEventListener('click', openReg);
    document.getElementById('btn-close-register')?.addEventListener('click', closeReg);
    document.getElementById('btn-cancel-register')?.addEventListener('click', closeReg);
    modalReg?.addEventListener('click', e => { if (e.target === modalReg) closeReg(); });

    document.getElementById('register-form')?.addEventListener('submit', async e => {
      e.preventDefault();
      const okBox  = document.getElementById('reg-success-box');
      const errBox = document.getElementById('reg-error-box');
      const btn    = document.getElementById('btn-submit-register');
      if (okBox) okBox.style.display = 'none';
      if (errBox) errBox.style.display = 'none';

      const docInput = document.getElementById('reg-doc');
      if (!docInput?.files?.length) {
        if (errBox) { errBox.textContent = 'Please attach your verification document.'; errBox.style.display = 'block'; }
        return;
      }

      const fd = new FormData();
      fd.append('full_name', document.getElementById('reg-name')?.value?.trim() || '');
      fd.append('email', document.getElementById('reg-email')?.value?.trim() || '');
      fd.append('phone', document.getElementById('reg-phone')?.value?.trim() || '');
      fd.append('employee_id', document.getElementById('reg-emp-id')?.value?.trim() || '');
      fd.append('zone', document.getElementById('reg-zone')?.value || '');
      fd.append('document', docInput.files[0]);

      if (btn) { btn.disabled = true; btn.textContent = 'Submitting Documents…'; }
      try {
        const res = await fetch(`${this.apiBase}/api/v1/auth/register`, { method: 'POST', body: fd });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.detail || 'Registration submission failed.');
        if (okBox) {
          okBox.innerHTML = `<strong>Submitted for Verification!</strong> Reference ID: <strong>${data.reg_id}</strong>. Your documents have been queued for DoCA Admin approval.`;
          okBox.style.display = 'block';
        }
        e.target.reset();
      } catch (err) {
        if (errBox) { errBox.textContent = err.message; errBox.style.display = 'block'; }
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = 'Submit Documents for Verification'; }
      }
    });

    // Accessibility bar (A-, A, A+, Dark/Day mode) & Language toggle (handled in _initAccessibilityAndI18n)

    // Gazette modal — header button + sidebar button
    this.btnOpenGazette?.addEventListener('click', () => { this.modalGazette.style.display = 'flex'; });
    this.btnCloseGazette?.addEventListener('click', () => { this.modalGazette.style.display = 'none'; });
    this.modalGazette?.addEventListener('click', e => { if(e.target === this.modalGazette) this.modalGazette.style.display = 'none'; });
    const sbGazette = document.getElementById('btn-open-gazette-sb');
    if (sbGazette) sbGazette.addEventListener('click', () => { this.modalGazette.style.display = 'flex'; });

    // Sidebar sub-nav collapse toggle (Upload & Verify parent)
    if (this.navItemVerify) {
      this.navItemVerify.querySelector('.sidebar-nav-link')?.addEventListener('click', () => {
        this.navItemVerify.classList.toggle('open');
        const sub = this.subVerification;
        sub?.classList.toggle('open');
        this.showPage('inspection');
      });
    }

    // Upload
    this.dropzone.addEventListener('click', () => this.fileInput.click());
    this.fileInput.addEventListener('change', e => this._handleFiles(e.target.files));
    ['dragenter','dragover'].forEach(ev => this.dropzone.addEventListener(ev, e => { e.preventDefault(); this.dropzone.classList.add('drag-over'); }));
    ['dragleave','drop']    .forEach(ev => this.dropzone.addEventListener(ev, e => { e.preventDefault(); this.dropzone.classList.remove('drag-over'); }));
    this.dropzone.addEventListener('drop', e => { if(e.dataTransfer?.files) this._handleFiles(e.dataTransfer.files); });

    this.btnContinue.addEventListener('click', () => this.goToStep(2));
    this.btnBackS1  .addEventListener('click', () => this.goToStep(1));
    this.productForm.addEventListener('submit', e => { e.preventDefault(); this._saveProduct(); this._runVerification(); });

    // Result actions — Pure PDF Generation & Escalation to Higher Officials
    this.btnDlPass   .addEventListener('click', () => this.downloadReportPDF());
    this.btnPrintFail.addEventListener('click', () => this.downloadReportPDF());
    this.btnUploadHigher?.addEventListener('click', () => this._escalateCurrentReport());
    this.btnComplaint.addEventListener('click', () => this._escalateCurrentReport());
    this.btnIgnore.addEventListener('click', () => {
      this._showToast('ignored', 'Case archived as "Ignored / No Further Action" on officer record. Case closed.');
      this.btnIgnore.disabled = true;
    });
    this.btnReverify.addEventListener('click', () => this._reverify());

    // Upload Success Modal handlers
    const modalUpload = document.getElementById('modal-upload-success');
    const closeUpload = () => { if (modalUpload) modalUpload.style.display = 'none'; };
    document.getElementById('btn-close-upload-success')?.addEventListener('click', closeUpload);
    document.getElementById('btn-upload-ok')?.addEventListener('click', closeUpload);
    document.getElementById('btn-upload-view-history')?.addEventListener('click', () => {
      closeUpload();
      this.showPage('history');
    });
    modalUpload?.addEventListener('click', e => { if (e.target === modalUpload) closeUpload(); });

    // Contact form send
    const btnSendContact = document.getElementById('btn-send-contact');
    if (btnSendContact) {
      btnSendContact.addEventListener('click', () => {
        const toast = document.getElementById('contact-success-toast');
        if (toast) { toast.style.display = 'flex'; }
      });
    }

    // Nav links (top horizontal)
    document.querySelectorAll('.nav-link').forEach(link => {
      link.addEventListener('click', function() {
        document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
        this.classList.add('active');
      });
    });
  }

  /* ── Auth ─────────────────────────────────────────────────── */
  openInspectionOrPromptLogin() {
    if (this.isLoggedIn) {
      this.viewLogin.style.display = 'none';
      this.viewWorkspace.style.display = 'block';
      this.showPage('inspection');
      this.goToStep(1);
      return;
    }
    const notice = document.getElementById('login-history-notice');
    if (notice) {
      notice.textContent = 'Please sign in with your authorized Inspector Email & Password to start an inspection.';
      notice.style.display = 'block';
    }
    document.getElementById('officer-id')?.focus();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  _login(name, role, email = '') {
    this.isLoggedIn = true;
    this.currentOfficer = { name, role, email };
    this.viewLogin.style.display     = 'none';
    this.viewWorkspace.style.display = 'block';

    // Show officer chip & Inspector History nav links
    this.officerChip.style.display = 'flex';
    const navHist = document.getElementById('nav-link-history');
    const drwHist = document.getElementById('drawer-link-history');
    const notice  = document.getElementById('login-history-notice');
    if (navHist) navHist.style.display = '';
    if (drwHist) drwHist.style.display = '';
    if (notice)  notice.style.display = 'none';

    document.getElementById('officer-display-name').textContent = name;
    document.getElementById('officer-display-role').textContent = role;
    const initials = name.split(' ').filter(p => /^[A-Z]/.test(p)).slice(0,2).map(p=>p[0]).join('') || 'IN';
    document.getElementById('officer-avatar-initials').textContent = initials;

    // Sync sidebar, drawer, and PDF report officer identity
    const sbName = document.getElementById('sidebar-officer-name');
    const sbMeta = document.getElementById('sidebar-officer-meta');
    const drwName = document.getElementById('drawer-officer-name');
    const drwRole = document.getElementById('drawer-officer-role');
    const drwAv   = document.getElementById('drawer-officer-avatar');
    const repOff  = document.getElementById('rep-officer');
    if (sbName)  sbName.textContent  = name;
    if (sbMeta)  sbMeta.textContent  = role;
    if (drwName) drwName.textContent = name;
    if (drwRole) drwRole.textContent = role;
    if (drwAv)   drwAv.textContent   = initials;
    if (repOff)  repOff.textContent  = `${name} (${role})`;

    if (this.navBadge) this.navBadge.style.display = 'inline-flex';
    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
    document.getElementById('nav-link-home')?.classList.add('active');
    this._checkBackendHealth();
    this._loadHistory();
    this.showPage('inspection');
    this.goToStep(1);
  }

  _logout() {
    this.isLoggedIn = false;
    this.viewLogin.style.display     = 'block';
    this.viewWorkspace.style.display = 'none';
    this.officerChip.style.display   = 'none';
    if (this.navBadge) this.navBadge.style.display      = 'none';
    const navHist = document.getElementById('nav-link-history');
    const drwHist = document.getElementById('drawer-link-history');
    if (navHist) navHist.style.display = 'none';
    if (drwHist) drwHist.style.display = 'none';
    this.historyItems   = [];
    this.iterationCount = 1;
    this.uploadedFiles  = [];
    this.activeChecks   = null;
  }

  /* ── File Handling ────────────────────────────────────────── */
  _handleFiles(fileList) {
    this.uploadAlert.style.display = 'none';
    const allowed = ['.pdf','.jpg','.jpeg','.png'];
    const rejected = [];

    Array.from(fileList).forEach(f => {
      const ext = '.' + f.name.split('.').pop().toLowerCase();
      if (!allowed.includes(ext)) { rejected.push(f.name); return; }
      if (!this.uploadedFiles.some(u => u.name === f.name)) {
        const fileObj = { name: f.name, size: this._fmtSize(f.size), ext: ext.replace('.','').toUpperCase(), rawFile: f };
        if (['.jpg','.jpeg','.png'].includes(ext)) {
          const reader = new FileReader();
          reader.onload = e => {
            this.uploadedImagePreview = e.target.result;
            this._updateDropzonePreview();
          };
          reader.readAsDataURL(f);
        } else if (ext === '.pdf') {
          this.uploadedImagePreview = null;
        }
        this.uploadedFiles.push(fileObj);
      }
    });

    // If custom files uploaded, clear previous sample checks
    if (this.uploadedFiles.length && !this.productData.name) {
      this.activeChecks = null;
    }

    if (rejected.length) {
      this._showAlert('error', `Rejected ${rejected.length} file(s): <strong>${rejected.join(', ')}</strong> — Accept ONLY: PDF, JPG, PNG.`);
    }
    this._renderFileList();
    this._updateDropzonePreview();
  }

  /* ── Update In-Box Dropzone Photo / Document Preview ───────── */
  _updateDropzonePreview() {
    const defaultBox = document.getElementById('dropzone-default');
    const previewBox = document.getElementById('dropzone-preview');
    const imgElem    = document.getElementById('dropzone-img-elem');
    const pdfBadge   = document.getElementById('dropzone-pdf-badge');
    const nameElem   = document.getElementById('dropzone-preview-name');
    const sizeElem   = document.getElementById('dropzone-preview-size');

    if (!defaultBox || !previewBox) return;

    if (this.uploadedFiles && this.uploadedFiles.length > 0) {
      const file = this.uploadedFiles[0];
      defaultBox.style.display = 'none';
      previewBox.style.display = 'block';

      if (nameElem) nameElem.textContent = file.name;
      if (sizeElem) sizeElem.textContent = file.size || '1.4 MB';

      if (file.ext === 'PDF') {
        if (imgElem) imgElem.style.display = 'none';
        if (pdfBadge) pdfBadge.style.display = 'flex';
      } else {
        if (pdfBadge) pdfBadge.style.display = 'none';
        if (imgElem) {
          imgElem.src = this.uploadedImagePreview || '';
          imgElem.style.display = 'block';
        }
      }
    } else {
      defaultBox.style.display = 'block';
      previewBox.style.display = 'none';
    }
  }

  _fmtSize(bytes) {
    if (!bytes) return '—';
    const k=1024, units=['B','KB','MB','GB'];
    const i = Math.floor(Math.log(bytes)/Math.log(k));
    return +(bytes/Math.pow(k,i)).toFixed(1)+' '+units[i];
  }

  _renderFileList() {
    this.fileList.innerHTML = '';
    if (!this.uploadedFiles.length) {
      this.filesWrap.style.display  = 'none';
      this.btnContinue.disabled     = true;
      return;
    }
    this.filesWrap.style.display = 'block';
    this.btnContinue.disabled    = false;

    this.uploadedFiles.forEach((f, idx) => {
      const li = document.createElement('li');
      li.className = 'file-list-item';
      li.innerHTML = `
        <span class="file-type-pill ${f.ext === 'PDF' ? 'pdf' : 'image'}">${f.ext}</span>
        <span class="file-name" title="${f.name}">${f.name}</span>
        <span class="file-size">${f.size}</span>
        <button type="button" class="btn-remove" data-idx="${idx}" title="Remove file">&times;</button>`;
      li.querySelector('.btn-remove').addEventListener('click', e => {
        this.uploadedFiles.splice(+e.currentTarget.dataset.idx, 1);
        if (!this.uploadedFiles.length) {
          this.uploadedImagePreview = null;
        }
        this._renderFileList();
        this._updateDropzonePreview();
      });
      this.fileList.appendChild(li);
    });
  }

  _showAlert(type, html) {
    this.uploadAlert.className = `alert-box ${type}`;
    const iconSvg = type === 'error'
      ? '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
      : type === 'info'
      ? '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>'
      : '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg>';
    this.uploadAlert.innerHTML = `<span class="alert-box-icon">${iconSvg}</span><span>${html}</span>`;
    this.uploadAlert.style.display = 'flex';
  }

  /* ── Sample Loader ────────────────────────────────────────── */
  loadSample(id) {
    const s = SAMPLE_PRODUCTS.find(x => x.id === id);
    if (!s) return;
    this.uploadedFiles = [{ name: s.mockFileName, size: s.fileSize, ext: s.fileType.includes('pdf') ? 'PDF' : 'IMAGE' }];
    this.uploadedImagePreview = s.mockImage || null;
    this.productData   = { name: s.name, category: s.category, batchId: s.batchId, qty: s.ruleChecks.rule_6_1_c?.detectedText||'', notes: s.description };
    this.activeChecks  = s.ruleChecks;
    this._populateForm();
    this._renderFileList();
    this._updateDropzonePreview();
    this.uploadAlert.style.display = 'none';
    this.goToStep(1);
  }

  _populateForm() {
    this.pName.value  = this.productData.name     || '';
    this.pCat.value   = this.productData.category  || '';
    this.pBatch.value = this.productData.batchId   || '';
    this.pQty.value   = this.productData.qty       || '';
    this.pNotes.value = this.productData.notes     || '';
  }

  _saveProduct() {
    const name = (this.pName?.value?.trim()) || (this.productData?.name) || 'Packaged Commodity';
    const category = (this.pCat?.value) || (this.productData?.category) || 'FMCG / Packaged Goods';
    const batchId = (this.pBatch?.value?.trim()) || (this.productData?.batchId) || 'BATCH-2026-REG';
    const qty = (this.pQty?.value?.trim()) || (this.productData?.qty) || '200 g';
    const notes = (this.pNotes?.value?.trim()) || (this.productData?.notes) || 'Routine market surveillance inspection sample.';

    this.productData = { name, category, batchId, qty, notes };
  }

  /* ── Step Navigation ──────────────────────────────────────── */
  goToStep(n) {
    // Ensure inspection page is shown (but only switch if needed)
    if (this.currentPage !== 'inspection') this.showPage('inspection');
    this.currentStep = n;
    [this.step1, this.step2, this.step3].forEach((el, i) => {
      el.style.display = (i+1 === n) ? 'block' : 'none';
    });
    this.stepNav.forEach((el, i) => {
      el.classList.remove('active','done');
      if (i+1 === n)      el.classList.add('active');
      else if (i+1 < n)   el.classList.add('done');
    });

    // Update sidebar sub-nav active state
    ['sub-step1','sub-step2','sub-step3'].forEach((id,i) => {
      const el = document.getElementById(id);
      if (el) el.classList.toggle('active', i+1 === n);
    });
    // Open sub-nav
    if (this.subVerification) this.subVerification.classList.add('open');
    if (this.navItemVerify)   this.navItemVerify.classList.add('open');

    const labels = ['Upload Product Files', 'Enter Product Details', 'Verification Result'];
    if (this.bcCurrentStep) this.bcCurrentStep.textContent = labels[n-1] || '';

    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  /* ── Page Navigation (sidebar) ────────────────────────────── */
  showPage(page) {
    this.currentPage = page;
    const pages = {
      inspection: 'page-inspection',
      history: 'page-history',
      amendments: 'page-amendments',
      about: 'page-about',
      contact: 'page-contact'
    };
    Object.entries(pages).forEach(([key, id]) => {
      const el = document.getElementById(id);
      if (el) el.style.display = (key === page) ? 'block' : 'none';
    });

    // Hero banner only on inspection
    const hero = document.getElementById('hero-banner-inspection');
    if (hero) hero.style.display = (page === 'inspection') ? 'block' : 'none';

    // Sidebar active states
    ['nav-inspection','nav-history','nav-amendments','nav-about','nav-contact'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.classList.remove('active');
    });
    const activeNavId =
      page === 'inspection' ? 'nav-inspection' :
      page === 'history'    ? 'nav-history' :
      page === 'amendments' ? 'nav-amendments' :
      page === 'about'      ? 'nav-about' : 'nav-contact';
    const activeEl = document.getElementById(activeNavId);
    if (activeEl) activeEl.classList.add('active');

    // Update breadcrumb section
    const bcSection = document.getElementById('bc-section');
    const bcCurrent = document.getElementById('bc-current-step');
    if (bcSection && bcCurrent) {
      if (page === 'inspection') { bcSection.textContent = 'Product Inspection'; }
      else if (page === 'history') { bcSection.textContent = 'Inspector Workbench'; bcCurrent.textContent = 'Inspector History'; }
      else if (page === 'amendments') { bcSection.textContent = 'Portal Information'; bcCurrent.textContent = 'Amendments History'; }
      else if (page === 'about') { bcSection.textContent = 'Portal Information'; bcCurrent.textContent = 'About Us'; }
      else if (page === 'contact') { bcSection.textContent = 'Portal Information'; bcCurrent.textContent = 'Contact Us'; }
    }

    if (page === 'history') {
      this._loadHistory();
    }

    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  /* ── Accessibility (A-/A/A+, Dark/Day) & Language (EN/HI) ─── */
  _initAccessibilityAndI18n() {
    // 1. Font Scale (uses CSS zoom so px-based government layout scales cleanly)
    const btnDec  = document.getElementById('btn-font-dec');
    const btnNorm = document.getElementById('btn-font-norm');
    const btnInc  = document.getElementById('btn-font-inc');
    let fontScale = parseFloat(localStorage.getItem('lm_font_scale') || '1');
    if (Number.isNaN(fontScale) || fontScale < 0.8 || fontScale > 1.3) fontScale = 1;

    const applyFontScale = (scale) => {
      fontScale = Math.min(1.25, Math.max(0.85, Math.round(scale * 100) / 100));
      document.body.style.zoom = String(fontScale);
      localStorage.setItem('lm_font_scale', String(fontScale));
      [btnDec, btnNorm, btnInc].forEach(b => b?.classList.remove('active'));
      if (fontScale < 0.98) btnDec?.classList.add('active');
      else if (fontScale > 1.02) btnInc?.classList.add('active');
      else btnNorm?.classList.add('active');
    };
    applyFontScale(fontScale);

    btnDec?.addEventListener('click', () => applyFontScale(fontScale - 0.08));
    btnNorm?.addEventListener('click', () => applyFontScale(1.0));
    btnInc?.addEventListener('click', () => applyFontScale(fontScale + 0.08));

    // 2. Dark / Day Mode Toggle
    const btnContrast = document.getElementById('btn-contrast');
    const applyTheme = (isDark) => {
      document.body.classList.toggle('dark-mode', isDark);
      document.body.classList.toggle('high-contrast', isDark);
      localStorage.setItem('lm_dark_mode', isDark ? '1' : '0');
      if (btnContrast) {
        btnContrast.classList.toggle('active', isDark);
        btnContrast.textContent = isDark ? '☀' : '◑';
        btnContrast.title = isDark ? 'Switch to Day Mode' : 'Switch to Dark / High-Contrast Mode';
      }
    };
    applyTheme(localStorage.getItem('lm_dark_mode') === '1');
    btnContrast?.addEventListener('click', () => {
      applyTheme(!document.body.classList.contains('dark-mode'));
    });

    // 3. English <-> Hindi Language Toggle (Full-Site DOM Translation)
    const btnEn = document.getElementById('lang-en');
    const btnHi = document.getElementById('lang-hi');

    const applyLang = (lang) => {
      this.currentLang = lang;
      localStorage.setItem('lm_lang', lang);
      btnEn?.classList.toggle('active', lang === 'en');
      btnHi?.classList.toggle('active', lang === 'hi');
      applyFullPageLanguage(lang);
    };

    const savedLang = localStorage.getItem('lm_lang') || 'en';
    applyLang(savedLang);
    btnEn?.addEventListener('click', () => applyLang('en'));
    btnHi?.addEventListener('click', () => applyLang('hi'));
  }

  /* ── Backend Health Check ─────────────────────────────────── */
  async _checkBackendHealth() {
    if (!this.apiStatusBadge || !this.apiStatusText) return;
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 2000);
      const res = await fetch(`${this.apiBase}/health`, { signal: controller.signal });
      clearTimeout(timer);
      if (res.ok) {
        this.apiOnline = true;
        this.apiStatusBadge.className = 'api-status-badge online';
        this.apiStatusText.textContent = 'OCR Engine Connected';
        if (this.currentLang === 'hi') applyFullPageLanguage('hi');
        return;
      }
    } catch {
      // Backend offline — fall back to client-side demo mode
    }
    this.apiOnline = false;
    this.apiStatusBadge.className = 'api-status-badge offline';
    this.apiStatusText.textContent = 'Demo Mode (OCR Offline)';
    if (this.currentLang === 'hi') applyFullPageLanguage('hi');
  }

  /* ── Verification ─────────────────────────────────────────── */
  async _runVerification() {
    const imageFiles = (this.uploadedFiles || []).filter(f => f.rawFile && f.ext !== 'PDF');
    this.lastBackendReport = null;

    if (imageFiles.length > 0) {
      const origBtnHtml = this.btnSubmitVerify ? this.btnSubmitVerify.innerHTML : '';
      if (this.btnSubmitVerify) {
        this.btnSubmitVerify.disabled = true;
        this.btnSubmitVerify.innerHTML = `<svg class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="12" cy="12" r="10" stroke-dasharray="32" stroke-dashoffset="12"/></svg> Scanning Label via OCR…`;
      }

      try {
        const report = await this._scanWithBackend(imageFiles);
        this.lastBackendReport = report;
        this.evaluation = this._mapBackendReportToEvaluation(report);
        this.apiOnline = true;
        if (this.apiStatusBadge) {
          this.apiStatusBadge.className = 'api-status-badge online';
          this.apiStatusText.textContent = 'OCR Engine Connected';
        }
        this._renderResult(this.evaluation);
        this._renderOcrEvidence(report);
        this.goToStep(3);
        this.sessionCount++;
        if (this.sidebarSessionCount) this.sidebarSessionCount.textContent = `${this.sessionCount} check${this.sessionCount!==1?'s':''}`;
        return;
      } catch (err) {
        console.warn('FastAPI OCR scan failed, falling back to local rules engine:', err);
        this._showAlert('warn', `OCR backend unreachable or returned an error (${err.message}). Showing local prototype rule evaluation.`);
      } finally {
        if (this.btnSubmitVerify) {
          this.btnSubmitVerify.disabled = false;
          this.btnSubmitVerify.innerHTML = origBtnHtml;
        }
      }
    }

    // Fallback / Sample Product / PDF mode
    if (!this.activeChecks) this.activeChecks = this._defaultChecks();
    this.evaluation = LEGAL_METROLOGY_RULES_2026.evaluateProductCompliance(this.productData, this.activeChecks);
    this._renderResult(this.evaluation);
    this._renderOcrEvidence(null);
    this.goToStep(3);
    // Update session counter
    this.sessionCount++;
    if (this.sidebarSessionCount) this.sidebarSessionCount.textContent = `${this.sessionCount} check${this.sessionCount!==1?'s':''}`;
  }

  async _scanWithBackend(imageFiles) {
    const fd = new FormData();
    const shape = this.pShape?.value || 'rectangular';
    const isCurved = Boolean(this.pCurved?.checked) || shape === 'cylindrical';
    const isImported = Boolean(this.pImported?.checked);

    if (this.pWidth?.value)    fd.append('panel_width_cm', this.pWidth.value);
    if (this.pHeight?.value)   fd.append('panel_height_cm', this.pHeight.value);
    if (this.pCircumf?.value)  fd.append('circumference_cm', this.pCircumf.value);
    fd.append('package_shape', shape);
    fd.append('is_imported', String(isImported));

    let endpoint = `${this.apiBase}/api/v1/inspections/scan`;
    if (imageFiles.length === 1) {
      fd.append('file', imageFiles[0].rawFile);
      fd.append('is_curved', String(isCurved));
    } else {
      endpoint = `${this.apiBase}/api/v1/inspections/scan-multi`;
      const panelNames = ['front_pdp', 'back_panel', 'side_1', 'side_2'];
      const usedNames = imageFiles.map((_, idx) => panelNames[idx] || `panel_${idx + 1}`);
      imageFiles.forEach(f => fd.append('files', f.rawFile));
      fd.append('panel_names_json', JSON.stringify(usedNames));
      fd.append('curved_flags_json', JSON.stringify(imageFiles.map(() => isCurved)));
    }

    const res = await fetch(endpoint, { method: 'POST', body: fd });
    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || `HTTP ${res.status}`);
    }
    return res.json();
  }

  _mapBackendReportToEvaluation(report) {
    const fields = report.fields || [];
    const violations = (report.violations || []).map(v => {
      const matchedField = fields.find(f => f.field_key === v.field_key);
      return {
        ruleNo: v.rule_code || 'LMPC-RULE',
        penaltySection: `${v.severity || 'MAJOR'} · ${v.statutory_citation || 'LM Act 2009 Sec 36'}`,
        title: v.title,
        detectedText: matchedField?.value ? `${matchedField.value}${matchedField.panel ? ` (${matchedField.panel})` : ''}` : 'Not detected on scanned label',
        reason: v.description
      };
    });

    const violatedKeys = new Set((report.violations || []).map(v => v.field_key));
    const passedDeclarations = fields
      .filter(f => f.found && !violatedKeys.has(f.field_key))
      .map(f => ({
        ruleNo: f.field_key.toUpperCase().replace(/_/g, ' '),
        title: f.label,
        detectedText: `${f.value || 'Detected'}${f.estimated_height_mm ? ` · Est. ${f.estimated_height_mm} mm` : ''}${f.confidence ? ` (${Math.round(f.confidence * 100)}% conf.)` : ''}`
      }));

    return {
      isPass: report.status === 'COMPLIANT',
      score: typeof report.compliance_score === 'number' ? report.compliance_score : 0,
      violations,
      passedDeclarations
    };
  }

  _renderOcrEvidence(report) {
    if (!this.ocrEvidencePanel) return;
    if (!report) {
      this.ocrEvidencePanel.style.display = 'none';
      return;
    }

    this.ocrEvidencePanel.style.display = 'block';
    const calib = report.pdp_calibration || {};
    if (this.ocrCalibNote) {
      this.ocrCalibNote.textContent = calib.min_required_font_mm
        ? `PDP Area: ${calib.pdp_area_cm2} cm² · Min Rule 7 Font Height: ${calib.min_required_font_mm} mm`
        : (calib.note || 'Extracted via FastAPI + OpenCV/Tesseract Pipeline');
    }
    if (this.ocrEnginePill) {
      this.ocrEnginePill.textContent = report.panels_scanned
        ? `MULTI-PANEL (${report.panels_scanned.length})`
        : 'LIVE OCR';
    }
    if (this.ocrRawText) {
      this.ocrRawText.textContent = report.raw_text || '(No text extracted)';
    }

    const fields = report.fields || [];
    if (this.ocrLegend) {
      this.ocrLegend.innerHTML = fields.map(f => `
        <span class="ocr-legend-chip ${f.found ? 'found' : 'missing'}">
          ${f.found ? '✓' : '✕'} ${f.label}
        </span>`).join('');
    }

    if (this.ocrPreviewImg && this.ocrBboxSvg) {
      this.ocrPreviewImg.src = this.uploadedImagePreview || '';
      const dims = report.image_dimensions_px;
      this.ocrBboxSvg.innerHTML = '';
      if (dims && dims.width && dims.height) {
        this.ocrBboxSvg.setAttribute('viewBox', `0 0 ${dims.width} ${dims.height}`);
        const violatedKeys = new Set((report.violations || []).map(v => v.field_key));
        fields.forEach(f => {
          if (!f.found || !Array.isArray(f.bbox) || f.bbox.length < 4) return;
          const [x, y, w, h] = f.bbox;
          const isWarn = violatedKeys.has(f.field_key);
          const stroke = isWarn ? '#DC2626' : '#16A34A';
          const fill   = isWarn ? 'rgba(220,38,38,0.14)' : 'rgba(22,163,74,0.14)';
          const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
          rect.setAttribute('x', x);
          rect.setAttribute('y', y);
          rect.setAttribute('width', w);
          rect.setAttribute('height', h);
          rect.setAttribute('fill', fill);
          rect.setAttribute('stroke', stroke);
          rect.setAttribute('stroke-width', Math.max(2, Math.round(dims.width / 240)));
          this.ocrBboxSvg.appendChild(rect);
        });
      }
    }
  }

  _defaultChecks() {
    const failName = this.productData.name.toLowerCase().includes('fail');
    return {
      rule_6_1_a: { status:'pass', detectedText:'Registered Mfg: Industrial Area, Phase II, New Delhi - 110020' },
      rule_6_1_b: { status:'pass', detectedText: this.productData.name || 'Packaged Commodity' },
      rule_6_1_c: { status:'pass', detectedText: this.productData.qty || 'Net Qty: 250 g' },
      rule_6_1_d: { status:'pass', detectedText:'Mfg Date: 03/2026' },
      rule_6_1_e: { status: failName ? 'fail' : 'pass', detectedText:'MRP ₹199.00 (Incl. of all taxes) | USP: ₹0.80 / g', reason:'Unit Sale Price missing.' },
      rule_6_1_f: { status:'pass', detectedText:'Helpline: 1800-11-4000 | Email: care@consumerconnect.gov.in' },
      rule_6_1_g: { status:'pass', detectedText:'Country of Origin: India' },
      rule_9_font: { status:'pass', measuredHeightMm:2.5, requiredHeightMm:2.0 }
    };
  }

  /* ── Result Rendering ─────────────────────────────────────── */
  _renderResult(ev) {
    // Reset actions
    this.inlineToast.style.display = 'none';
    this.btnComplaint.disabled = false;
    this.btnIgnore.disabled    = false;

    if (ev.isPass) {
      this.resultBanner.className   = 'result-banner pass';
      this.resultIcon.textContent   = '✓';
      this.resultHeading.textContent= 'Verification Successful (सत्यापन सफल)';
      this.resultDesc.textContent   = `All ${ev.passedDeclarations.length} mandatory declarations comply with Legal Metrology Rules 2011 (Amended 2026). Compliance Score: ${ev.score}%`;
      this.btnDlPass.style.display  = 'inline-flex';
      this.failActionBar.style.display = 'none';
      this.violationsWrap.style.display= 'none';
      if (this.resultColumns) {
        this.resultColumns.classList.remove('has-violations');
        this.resultColumns.style.gridTemplateColumns = '';
      }
    } else {
      this.resultBanner.className      = 'result-banner fail';
      this.resultIcon.textContent      = '✕';
      this.resultHeading.textContent   = 'Verification Unsuccessful (सत्यापन असफल)';
      this.resultDesc.textContent      = `${ev.violations.length} legal violation(s) identified under Section 36, Legal Metrology Act 2009 & PCR Rules 2011/2026.`;
      this.btnDlPass.style.display     = 'none';
      this.failActionBar.style.display = 'block';
      this.violationsWrap.style.display= 'block';
      if (this.resultColumns) {
        this.resultColumns.classList.add('has-violations');
        this.resultColumns.style.gridTemplateColumns = '';
      }

      this.violationsList.innerHTML = ev.violations.map(v => `
        <div class="violation-card">
          <div class="v-card-top">
            <span class="v-rule-tag">${v.ruleNo}</span>
            <span class="v-penalty-tag">${v.penaltySection}</span>
          </div>
          <div class="v-title">${v.title}</div>
          <div class="v-detected-box">
            <span class="v-detected-label">Detected on Package:</span>
            <span class="v-detected-val">${v.detectedText}</span>
          </div>
          <div class="v-legal">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
            <span>${v.reason}</span>
          </div>
        </div>`).join('');
    }

    // Passed declarations
    this.passedList.innerHTML = ev.passedDeclarations.map(p => `
      <div class="pass-check-item">
        <div class="check-tick">✓</div>
        <div>
          <div class="check-item-title">${p.ruleNo}: ${p.title}</div>
          <div class="check-item-val">${p.detectedText}</div>
        </div>
      </div>`).join('');

    // Synchronize all official report fields & save to backend history
    this._syncReportFields(ev);
    this.savePromise = this._saveReportToBackend(ev);
    if (this.currentLang === 'hi') applyFullPageLanguage('hi');
  }

  async _saveReportToBackend(ev) {
    if (!ev) return null;
    if (this.saveStatusPill) {
      this.saveStatusPill.className = 'save-status-pill saving';
      this.saveStatusPill.textContent = 'Saving to Database…';
    }
    if (this.btnUploadHigher) {
      this.btnUploadHigher.disabled = false;
      this.btnUploadHigher.textContent = 'Upload Report to Higher Officials';
    }

    const scanId = this.lastBackendReport?.scan_id || this.currentScanId || `insp-${Date.now()}`;
    this.currentScanId = scanId;
    const caseRef = (this.repCaseNum?.textContent || '').replace('CASE-REF:', '').trim() || `LM-2026-${Math.floor(10000+Math.random()*90000)}`;

    const payload = {
      scan_id: scanId,
      case_ref: caseRef,
      officer_name: this.currentOfficer.name,
      officer_zone: this.currentOfficer.role,
      product_name: this.productData.name || 'Packaged Commodity',
      category: this.productData.category || 'FMCG / Packaged Goods',
      batch_id: this.productData.batchId || 'BATCH-2026-REG',
      declared_qty: this.productData.qty || '—',
      notes: this.productData.notes || '',
      status: ev.isPass ? 'COMPLIANT' : 'NON_COMPLIANT',
      compliance_score: Math.round(ev.score || 0),
      attempt: this.iterationCount,
      image_url: this.lastBackendReport?.image_url || null,
      report_data: {
        evaluation: ev,
        backend_report: this.lastBackendReport || null
      }
    };

    try {
      const res = await fetch(`${this.apiBase}/api/v1/inspections/reports`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const saved = await res.json();
      this.currentScanId = saved.scan_id;
      if (this.saveStatusPill) {
        this.saveStatusPill.className = 'save-status-pill';
        this.saveStatusPill.textContent = `Saved in Database (${saved.case_ref})`;
      }
      await this._loadHistory();
      return saved;
    } catch (err) {
      if (this.saveStatusPill) {
        this.saveStatusPill.className = 'save-status-pill offline';
        this.saveStatusPill.textContent = `Save Error (${err.message})`;
      }
      return null;
    }
  }

  async _escalateCurrentReport(targetScanId = null) {
    if (!targetScanId && this.savePromise) {
      await this.savePromise;
    }
    const scanId = targetScanId || this.currentScanId;
    const authority = this.escalationTarget?.value || 'Central Enforcement Cell (DoCA)';
    if (!scanId) {
      this._showToast('complaint', 'Please complete an inspection first.');
      return;
    }

    try {
      const res = await fetch(`${this.apiBase}/api/v1/inspections/${encodeURIComponent(scanId)}/escalate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          target_authority: authority,
          remarks: this.productData?.notes || 'Submitted by inspecting officer via Legal Metrology Portal.'
        })
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const updated = await res.json();

      // Show unmistakable Uploaded Successfully pop-up modal
      const modalUpload = document.getElementById('modal-upload-success');
      if (modalUpload) {
        document.getElementById('upload-success-ref').textContent = updated.escalation_ref || 'DoCA/LM/2026';
        document.getElementById('upload-success-auth').textContent = authority;
        document.getElementById('upload-success-officer').textContent = this.currentOfficer.name;
        modalUpload.style.display = 'flex';
      }

      this._showToast('complaint', `Report uploaded to <strong>${authority}</strong>. Official Reference ID: <strong>${updated.escalation_ref}</strong>`);
      if (!targetScanId) {
        if (this.btnComplaint) this.btnComplaint.disabled = true;
        if (this.btnUploadHigher) {
          this.btnUploadHigher.disabled = true;
          this.btnUploadHigher.textContent = `Uploaded (${updated.escalation_ref})`;
        }
      }
      await this._loadHistory();
    } catch (err) {
      this._showToast('complaint', `Upload failed: ${err.message}`);
    }
  }

  async _loadHistory() {
    if (!this.isLoggedIn) {
      this.historyItems = [];
      if (this.sidebarHistoryCount) this.sidebarHistoryCount.textContent = '0';
      return;
    }
    try {
      const officerParam = encodeURIComponent(this.currentOfficer.name || '');
      const res = await fetch(`${this.apiBase}/api/v1/inspections/history?officer_name=${officerParam}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      this.historyItems = data.items || [];
      if (this.sidebarHistoryCount) {
        this.sidebarHistoryCount.textContent = String(this.historyItems.length);
      }
      this._renderHistory(this.historyItems);
    } catch {
      if (this.historyListWrap) {
        this.historyListWrap.innerHTML = `<div class="history-empty">Could not load history — ensure the FastAPI backend is running on <code>http://localhost:8000</code>.</div>`;
      }
    }
  }

  _renderHistory(items) {
    if (!this.historyListWrap) return;
    if (!items || items.length === 0) {
      this.historyListWrap.innerHTML = `<div class="history-empty">No saved inspection reports yet. Complete an inspection to save it to your history.</div>`;
      return;
    }

    this.historyListWrap.innerHTML = `<div class="history-grid">` + items.map(item => {
      const isPass = item.status === 'COMPLIANT';
      const dt = item.created_at ? new Date(item.created_at).toLocaleString('en-IN') : '—';
      const escBadge = item.escalated
        ? `<span class="history-badge escalated">Uploaded: ${item.escalation_ref || 'Higher Officials'}</span>`
        : '';
      return `
        <div class="history-item-card">
          <div class="history-item-main">
            <div class="history-item-title">
              <span>${item.product_name}</span>
              <span class="history-badge ${isPass ? 'pass' : 'fail'}">${isPass ? 'PASS' : 'FAIL'} · ${item.compliance_score}%</span>
              ${escBadge}
            </div>
            <div class="history-item-meta">
              Ref: <strong>${item.case_ref}</strong> &bull; Batch: ${item.batch_id} &bull; Qty: ${item.declared_qty} &bull; ${dt}
            </div>
          </div>
          <div class="history-item-actions">
            <button type="button" class="btn btn-sm btn-outline btn-hist-view" data-scan-id="${item.scan_id}">View / Print PDF</button>
            ${item.escalated ? '' : `<button type="button" class="btn btn-sm btn-primary btn-hist-escalate" data-scan-id="${item.scan_id}">Upload to Higher Officials</button>`}
          </div>
        </div>`;
    }).join('') + `</div>`;

    this.historyListWrap.querySelectorAll('.btn-hist-view').forEach(btn => {
      btn.addEventListener('click', () => this._openSavedReport(btn.dataset.scanId));
    });
    this.historyListWrap.querySelectorAll('.btn-hist-escalate').forEach(btn => {
      btn.addEventListener('click', () => this._escalateCurrentReport(btn.dataset.scanId));
    });
  }

  async _openSavedReport(scanId) {
    try {
      const res = await fetch(`${this.apiBase}/api/v1/inspections/${encodeURIComponent(scanId)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const item = await res.json();
      this.currentScanId = item.scan_id;
      this.productData = {
        name: item.product_name,
        category: item.category,
        batchId: item.batch_id,
        qty: item.declared_qty,
        notes: item.notes
      };
      this.iterationCount = item.attempt || 1;
      this.lastBackendReport = item.report_data?.backend_report || null;
      if (item.image_url) {
        this.uploadedImagePreview = `${this.apiBase}${item.image_url}`;
      }
      const ev = item.report_data?.evaluation || { isPass: item.status === 'COMPLIANT', score: item.compliance_score, violations: [], passedDeclarations: [] };
      this.evaluation = ev;
      if (this.repCaseNum) this.repCaseNum.textContent = `CASE-REF: ${item.case_ref}`;
      this.showPage('inspection');
      this._renderResult(ev);
      this._renderOcrEvidence(this.lastBackendReport);
      this.goToStep(3);
      if (this.saveStatusPill) {
        this.saveStatusPill.className = 'save-status-pill';
        this.saveStatusPill.textContent = `Loaded from History (${item.case_ref})`;
      }
    } catch (err) {
      console.error('Failed to open saved report:', err);
    }
  }

  /* ── Synchronize Report Fields ────────────────────────────── */
  _syncReportFields(ev) {
    if (!ev) return;
    this._saveProduct();

    const caseRef = (this.repCaseNum && this.repCaseNum.textContent && this.repCaseNum.textContent.includes('LM-'))
      ? this.repCaseNum.textContent
      : `CASE-REF: LM-2026-${Math.floor(10000+Math.random()*90000)}`;

    if (this.repCaseNum)  this.repCaseNum.textContent  = caseRef;
    if (this.repDate)     this.repDate.textContent     = `Date: ${new Date().toLocaleDateString('en-GB')}`;
    if (this.repName)     this.repName.textContent     = this.productData.name     || 'Packaged Commodity';
    if (this.repCategory) this.repCategory.textContent = this.productData.category  || 'FMCG / Packaged Goods';
    if (this.repBatch)    this.repBatch.textContent    = this.productData.batchId   || 'BATCH-2026-REG';
    if (this.repQty)      this.repQty.textContent      = this.productData.qty       || '200 g';
    if (this.repScore)    this.repScore.textContent    = `${ev.score}% (${ev.passedDeclarations.length}/${ev.passedDeclarations.length + ev.violations.length} Checks Passed)`;
    if (this.repAttempt)  this.repAttempt.textContent  = `Attempt #${this.iterationCount}`;
    if (this.repNotes)    this.repNotes.textContent    = this.productData.notes     || 'Routine market surveillance inspection sample.';

    // Sync Official Report Officer & Signature with logged-in inspector
    const rawOfficerName = (this.currentOfficer?.name || 'Inspector').replace(/\s*\(Inspector\)\s*$/i, '').trim();
    const officerZone    = this.currentOfficer?.role || 'Enforcement Zone';
    const repOff         = document.getElementById('rep-officer');
    const signCursive    = document.getElementById('rep-sign-cursive');
    const signName       = document.getElementById('rep-sign-name');
    const signRole       = document.getElementById('rep-sign-role');
    if (repOff)      repOff.textContent      = `${rawOfficerName} (${officerZone})`;
    if (signCursive) signCursive.textContent = rawOfficerName;
    if (signName)    signName.textContent    = `(${rawOfficerName}, LMO)`;
    if (signRole)    signRole.textContent    = `Authorised Legal Metrology Officer · ${officerZone}`;
    if (this.repStatus) {
      this.repStatus.textContent = ev.isPass ? 'PASS (COMPLIANT)' : 'FAIL (NON-COMPLIANT)';
      this.repStatus.style.color = ev.isPass ? '#166534' : '#991B1B';
      this.repStatus.style.whiteSpace = 'nowrap';
    }

    // 1. Verdict Banner inside PDF
    if (this.repVerdict) {
      if (ev.isPass) {
        this.repVerdict.innerHTML = `
          <div style="background: #F0FDF4; border: 1.5px solid #86EFAC; border-radius: 6px; padding: 9px 14px; display: flex; align-items: center; justify-content: space-between;">
            <div>
              <div style="font-size: 13px; font-weight: 800; color: #166534; letter-spacing: .4px;">
                CERTIFICATE OF STATUTORY COMPLIANCE
              </div>
              <div style="font-size: 10.5px; color: #15803D; margin-top: 2px;">
                Commodity complies with all declarations under Legal Metrology (PCR) Rules, 2011 (Amended 2026).
              </div>
            </div>
            <div style="background: #166534; color: #FFF; padding: 4px 10px; border-radius: 4px; font-size: 11px; font-weight: 800; flex-shrink: 0;">
              PASS · 100%
            </div>
          </div>`;
      } else {
        this.repVerdict.innerHTML = `
          <div style="background: #FEF2F2; border: 1.5px solid #FCA5A5; border-radius: 6px; padding: 9px 14px; display: flex; align-items: center; justify-content: space-between;">
            <div>
              <div style="font-size: 13px; font-weight: 800; color: #991B1B; letter-spacing: .4px;">
                OFFICIAL NOTICE OF NON-COMPLIANCE &amp; SEIZURE MEMO
              </div>
              <div style="font-size: 10.5px; color: #B91C1C; margin-top: 2px;">
                Action initiated under Section 36, Legal Metrology Act, 2009 for statutory declaration omissions.
              </div>
            </div>
            <div style="background: #991B1B; color: #FFF; padding: 4px 10px; border-radius: 4px; font-size: 11px; font-weight: 800; flex-shrink: 0;">
              FAIL · ${ev.score}%
            </div>
          </div>`;
      }
    }

    // 2. Official Government Emblem in PDF (uses inlined base64 to avoid canvas tainting)
    const repEmblem = document.getElementById('rep-govt-emblem');
    if (repEmblem && window.EMBLEM_DATA_URI) {
      repEmblem.src = window.EMBLEM_DATA_URI;
    }

    // 3. Evidence Label Image in PDF
    if (this.repEvidenceImg) {
      if (this.uploadedImagePreview) {
        this.repEvidenceImg.src = this.uploadedImagePreview;
        this.repEvidenceImg.style.display = 'block';
      } else {
        const fallbackSvg = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="200" height="130" viewBox="0 0 200 130"><rect width="100%" height="100%" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="2" rx="4"/><text x="100" y="60" font-family="sans-serif" font-size="11" font-weight="bold" fill="#64748B" text-anchor="middle">PRODUCT LABEL</text><text x="100" y="80" font-family="sans-serif" font-size="9" fill="#94A3B8" text-anchor="middle">EVIDENCE PHOTO</text></svg>`);
        this.repEvidenceImg.src = fallbackSvg;
        this.repEvidenceImg.style.display = 'block';
      }
    }
    if (this.repEvidenceName) {
      this.repEvidenceName.textContent = this.uploadedFiles[0]?.name || (this.productData.name ? `${this.productData.name.replace(/[^a-zA-Z0-9]/g, '_').substring(0, 16)}_label.jpg` : 'label_evidence.jpg');
    }

    // 3. Full Rule-by-Rule Audit Matrix
    const findingsWrap = document.getElementById('rep-findings-wrap');
    if (findingsWrap) {
      const allAuditRows = [
        ...ev.passedDeclarations.map(p => ({
          rule: p.ruleNo,
          title: p.title,
          detected: p.detectedText,
          status: 'COMPLIANT',
          isPass: true
        })),
        ...ev.violations.map(v => ({
          rule: v.ruleNo,
          title: v.title,
          detected: `${v.detectedText} — ${v.reason}`,
          status: `NON-COMPLIANT (${v.penaltySection})`,
          isPass: false
        }))
      ];

      findingsWrap.innerHTML = `
        <div style="margin-top: 8px; margin-bottom: 4px; font-size: 11.5px; font-weight: 700; color: #0B2545; border-bottom: 1.5px solid #0B2545; padding-bottom: 3px;">
          STATUTORY COMPLIANCE AUDIT RECORD — Rule 6 &amp; Rule 9 Verification Matrix
        </div>
        <table style="width: 100%; border-collapse: collapse; font-size: 10.5px; margin-top: 4px; margin-bottom: 8px; table-layout: fixed;">
          <thead>
            <tr style="background: #F1F5F9; text-align: left;">
              <th style="padding: 5px 8px; border: 1px solid #CBD5E1; width: 25%; font-size: 10px;">Rule No. &amp; Mandate</th>
              <th style="padding: 5px 8px; border: 1px solid #CBD5E1; width: 51%; font-size: 10px;">Detected Label Text / Observation</th>
              <th style="padding: 5px 8px; border: 1px solid #CBD5E1; width: 24%; text-align: center; font-size: 10px;">Audit Result</th>
            </tr>
          </thead>
          <tbody>
            ${allAuditRows.map(row => `
              <tr>
                <td style="padding: 4px 7px; border: 1px solid #E2E8F0; font-weight: 600; color: #1E293B; word-break: break-word;">
                  ${row.rule}<br><span style="font-size: 9.5px; font-weight: normal; color: #64748B;">${row.title}</span>
                </td>
                <td style="padding: 4px 7px; border: 1px solid #E2E8F0; color: #334155; word-break: break-word; font-size: 10px;">
                  ${row.detected}
                </td>
                <td style="padding: 4px 7px; border: 1px solid #E2E8F0; text-align: center; font-weight: 700; color: ${row.isPass ? '#166534' : '#991B1B'}; background: ${row.isPass ? '#F0FDF4' : '#FEF2F2'}; word-break: break-word; font-size: 10px;">
                  ${row.status}
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>
        ${!ev.isPass ? `
          <div style="background: #FEF2F2; border: 1px solid #FCA5A5; border-radius: 4px; padding: 6px 10px; font-size: 10px; color: #991B1B; margin-bottom: 6px; line-height: 1.35;">
            <strong>STATUTORY SHOW-CAUSE NOTICE:</strong> The above non-compliant declarations violate mandatory provisions under Legal Metrology (Packaged Commodities) Rules, 2011 (Amended 2026). Offence punishable under Section 36(1) of the Legal Metrology Act, 2009 with statutory penalty.
          </div>
        ` : `
          <div style="background: #F0FDF4; border: 1px solid #86EFAC; border-radius: 4px; padding: 6px 10px; font-size: 10px; color: #166534; margin-bottom: 6px; line-height: 1.35;">
            <strong>CERTIFICATE OF COMPLIANCE:</strong> The inspected packaged commodity complies with all mandatory statutory declarations and minimum numeral font height requirements under Legal Metrology Rules, 2011 (Amended 2026).
          </div>
        `}
      `;
    }
  }

  /* ── Pure PDF Generation ──────────────────────────────────── */
  downloadReportPDF() {
    this._saveProduct();
    if (!this.evaluation) {
      if (!this.activeChecks) this.activeChecks = this._defaultChecks();
      this.evaluation = LEGAL_METROLOGY_RULES_2026.evaluateProductCompliance(this.productData, this.activeChecks);
    }
    this._syncReportFields(this.evaluation);

    const reportElem = document.getElementById('official-report');
    if (!reportElem) return;

    const caseRef = this.repCaseNum ? this.repCaseNum.textContent.replace('CASE-REF:', '').trim() : 'REPORT';
    const prodName = (this.productData && this.productData.name) ? this.productData.name.replace(/[^a-zA-Z0-9_-]/g, '_').substring(0, 18) : 'Product';
    const filename = `Inspection_Report_${prodName}_${caseRef}.pdf`;

    const activeBtn = (this.evaluation && this.evaluation.isPass) ? this.btnDlPass : this.btnPrintFail;
    const origHtml = activeBtn ? activeBtn.innerHTML : '';
    if (activeBtn) {
      activeBtn.disabled = true;
      activeBtn.innerHTML = `
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="spin">
          <circle cx="12" cy="12" r="10" stroke-dasharray="32" stroke-dashoffset="12"/>
        </svg> Generating PDF...`;
    }

    reportElem.classList.add('pdf-copy-active');
    setTimeout(() => reportElem.classList.remove('pdf-copy-active'), 2000);

    // Apply PDF export styling to optimize document proportions for A4
    reportElem.classList.add('exporting-pdf');

    const finishExport = () => {
      reportElem.classList.remove('exporting-pdf');
      if (activeBtn) {
        activeBtn.disabled = false;
        activeBtn.innerHTML = origHtml;
      }
    };

    if (window.html2pdf) {
      const opt = {
        margin:       [8, 8, 8, 8],
        filename:     filename,
        image:        { type: 'jpeg', quality: 0.98 },
        html2canvas:  {
          scale: 2,
          useCORS: true,
          logging: false,
          letterRendering: true,
          scrollX: 0,
          scrollY: 0
        },
        jsPDF:        { unit: 'mm', format: 'a4', orientation: 'portrait' },
        pagebreak:    { mode: ['avoid-all', 'css', 'legacy'] }
      };

      window.html2pdf().set(opt).from(reportElem).save().then(() => {
        finishExport();
        this._showToast('complaint', `Official PDF downloaded successfully: <strong>${filename}</strong>`);
      }).catch(err => {
        console.error('PDF error:', err);
        finishExport();
        window.print();
      });
    } else {
      finishExport();
      window.print();
    }
  }

  /* ── Re-verification Loop ─────────────────────────────────── */
  _reverify() {
    this.iterationCount++;
    if (this.navAttemptNum) this.navAttemptNum.textContent = this.iterationCount;
    if (this.statAttemptHero) this.statAttemptHero.textContent = this.iterationCount;
    if (this.navBadge) this.navBadge.style.display     = 'inline-flex';

    // Keep product data pre-filled, clear only uploaded files
    this.uploadedFiles = [];
    this.uploadedImagePreview = null;
    this._renderFileList();
    this._updateDropzonePreview();
    this._populateForm();

    // Show info alert on upload step
    this.uploadAlert.style.display = 'none';
    this.goToStep(1);

    setTimeout(() => {
      this._showAlert('warn', `<strong>Re-verification Mode (Attempt #${this.iterationCount}):</strong> Product details are pre-filled from the previous inspection. Upload new / clearer label images and resubmit.`);
    }, 100);
  }

  /* ── Toast ────────────────────────────────────────────────── */
  _showToast(type, html) {
    this.inlineToast.className = `inline-toast ${type}`;
    this.inlineToast.innerHTML = html;
    this.inlineToast.style.display = 'block';
  }
}

document.addEventListener('DOMContentLoaded', () => {
  window.portalApp = new LegalMetrologyPortalApp();
});
