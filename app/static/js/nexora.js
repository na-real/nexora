/* NEXORA Frontend Controller — ES6+ */
(function () {
  "use strict";

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  const DEEDY_LEFT_KEYS = new Set(["education", "skills", "certifications", "additional"]);
  const OPTIONAL_SECTION_KEYS = new Set(["certifications", "achievements", "publications", "volunteering", "additional"]);

  function renderSectionHtml(sec) {
    const c = sec.content_json || {};
    let html = `<div class="nx-r-sec"><div class="nx-r-sec-title">${escapeHtml(sec.title)}</div>`;

    if (sec.section_key === "summary" || sec.section_key === "additional") {
      html += `<div class="nx-r-body">${escapeHtml(c.text || "").replace(/\n/g, "<br>")}</div>`;
    } else if (sec.section_key === "skills") {
      const items = c.items || [];
      const groups = c.groups || {};
      const groupEntries = Object.entries(groups).filter(([, vals]) => vals && vals.length);
      if (groupEntries.length > 0) {
        groupEntries.forEach(([cat, vals]) => {
          const label = cat.replace(/_/g, " ").replace(/\b\w/g, (ch) => ch.toUpperCase());
          html += `<div class="nx-r-skill-line"><strong>${escapeHtml(label)}:</strong> ${escapeHtml(vals.join(", "))}</div>`;
        });
      } else {
        html += `<div class="nx-r-skill-line">${escapeHtml(items.join(", "))}</div>`;
      }
    } else if (sec.section_key === "experience") {
      (c.items || []).forEach((it) => {
        const dates = [it.start_date, it.end_date].filter(Boolean).join(" – ");
        const bullets = String(it.responsibilities || "")
          .split(/\r?\n/)
          .concat(String(it.achievements || "").split(/\r?\n/))
          .map((l) => l.replace(/^[•\-*]\s*/, "").trim())
          .filter(Boolean);
        html += `<div class="nx-r-item">
          <div class="nx-r-split">
            <span class="nx-r-item-head">${escapeHtml(it.position || it.company || "")}</span>
            ${dates ? `<span class="nx-r-date">${escapeHtml(dates)}</span>` : ""}
          </div>
          ${(it.company && it.position) || it.location ? `
          <div class="nx-r-split nx-r-subrow">
            <span class="nx-r-italic">${escapeHtml(it.position ? (it.company || "") : "")}</span>
            ${it.location ? `<span class="nx-r-loc">${escapeHtml(it.location)}</span>` : ""}
          </div>` : ""}
          ${bullets.length ? `<ul class="nx-r-bullets">${bullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>` : ""}
          ${it.technologies ? `<div class="nx-r-item-meta"><em>Tech:</em> ${escapeHtml(it.technologies)}</div>` : ""}
        </div>`;
      });
    } else if (sec.section_key === "education") {
      (c.items || []).forEach((it) => {
        const deg = [it.degree, it.field_of_study].filter(Boolean).join(" — ");
        const dates = [it.start_date, it.graduation_date].filter(Boolean).join(" – ");
        const gpaTxt = it.gpa ? "GPA: " + it.gpa : "";
        html += `<div class="nx-r-item">
          <div class="nx-r-split">
            <span class="nx-r-item-head">${escapeHtml(it.institution || deg || "")}</span>
            ${dates ? `<span class="nx-r-date">${escapeHtml(dates)}</span>` : ""}
          </div>
          ${(deg && it.institution) || gpaTxt ? `
          <div class="nx-r-split nx-r-subrow">
            <span class="nx-r-italic">${escapeHtml(it.institution ? deg : "")}</span>
            ${gpaTxt ? `<span class="nx-r-loc">${escapeHtml(gpaTxt)}</span>` : ""}
          </div>` : ""}
          ${it.coursework ? `<div class="nx-r-item-meta"><strong>Coursework:</strong> ${escapeHtml(it.coursework)}</div>` : ""}
        </div>`;
      });
    } else if (sec.section_key === "projects") {
      (c.items || []).forEach((it) => {
        const bullets = String(it.responsibilities || "")
          .split(/\r?\n/)
          .map((l) => l.replace(/^[•\-*]\s*/, "").trim())
          .filter(Boolean);
        const links = [it.github_url, it.demo_url].filter(Boolean).join(" · ");
        html += `<div class="nx-r-item">
          <div class="nx-r-split">
            <span class="nx-r-item-head">${escapeHtml(it.title || "Project")}${it.technologies ? ` <span class="nx-r-proj-tech">| ${escapeHtml(it.technologies)}</span>` : ""}</span>
            ${links ? `<span class="nx-r-date">${escapeHtml(links)}</span>` : ""}
          </div>
          ${it.description ? `<div class="nx-r-body">${escapeHtml(it.description)}</div>` : ""}
          ${bullets.length ? `<ul class="nx-r-bullets">${bullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>` : ""}
          ${it.outcomes ? `<ul class="nx-r-bullets"><li>${escapeHtml(it.outcomes)}</li></ul>` : ""}
        </div>`;
      });
    } else {
      (c.items || []).forEach((it) => {
        if (typeof it === "string") {
          if (it.trim()) html += `<div class="nx-r-bullet-line">• ${escapeHtml(it)}</div>`;
        } else {
          const left = [it.name || it.title, it.issuer || it.organization].filter(Boolean).join(" — ");
          const dt = it.issue_date || it.date_label || "";
          if (left || dt) {
            html += `<div class="nx-r-split"><span class="nx-r-bullet-line">• ${escapeHtml(left)}</span>${dt ? `<span class="nx-r-date">${escapeHtml(dt)}</span>` : ""}</div>`;
          }
          if (it.description) html += `<div class="nx-r-item-meta" style="margin-left:12px;">${escapeHtml(it.description)}</div>`;
        }
      });
    }

    html += `</div>`;
    return html;
  }

  function sectionHasContent(sec) {
    const c = sec.content_json || {};
    if (sec.section_key === "summary" || sec.section_key === "additional") {
      return Boolean(String(c.text || "").trim());
    }
    if (sec.section_key === "skills") {
      const groups = c.groups || {};
      const hasGroup = Object.values(groups).some((vals) => Array.isArray(vals) && vals.length > 0);
      return hasGroup || (Array.isArray(c.items) && c.items.length > 0);
    }
    const items = Array.isArray(c.items) ? c.items : [];
    return items.some((it) => {
      if (typeof it === "string") return Boolean(it.trim());
      if (it && typeof it === "object") {
        return Object.values(it).some((v) => v !== null && v !== undefined && Boolean(String(v).trim()));
      }
      return false;
    });
  }

  // Reusable Resume Sheet Renderer (used in Resume Builder & Tailoring Approval Preview)
  function renderResumeSnapshotInto(containerEl, snapshot) {
    if (!containerEl || !snapshot) return;
    const tpl = snapshot.template_key || "classic_professional";
    const font = snapshot.font_size || "medium";
    const space = snapshot.spacing || "comfortable";
    containerEl.className = `nx-resume-sheet tpl-${tpl} font-${font} space-${space}`;

    const visibleSections = [...(snapshot.sections || [])]
      .sort((a, b) => (a.display_order || 0) - (b.display_order || 0))
      .filter((s) => s.is_visible !== false);

    const contactSec = visibleSections.find((s) => s.section_key === "contact");
    let html = "";

    if (contactSec) {
      const c = contactSec.content_json || {};
      const contactParts = [c.email, c.phone, c.location, c.linkedin_url, c.github_url, c.portfolio_url].filter(Boolean);
      html += `<div class="nx-r-header">
        <h2 class="nx-r-name">${escapeHtml(c.full_name || snapshot.title)}</h2>
        ${c.headline ? `<div class="nx-r-headline">${escapeHtml(c.headline)}</div>` : ""}
        <div class="nx-r-contact">${escapeHtml(contactParts.join("  |  "))}</div>
      </div>`;
    }

    const nonContact = visibleSections.filter((s) => s.section_key !== "contact" && sectionHasContent(s));
    if (tpl === "overleaf_deedy") {
      const leftHtml = nonContact.filter((s) => DEEDY_LEFT_KEYS.has(s.section_key)).map(renderSectionHtml).join("");
      const rightHtml = nonContact.filter((s) => !DEEDY_LEFT_KEYS.has(s.section_key)).map(renderSectionHtml).join("");
      html += `<div class="nx-r-deedy-grid">
        <div class="nx-r-deedy-left">${leftHtml}</div>
        <div class="nx-r-deedy-right">${rightHtml}</div>
      </div>`;
    } else {
      html += nonContact.map(renderSectionHtml).join("");
    }

    containerEl.innerHTML = html;
  }

  window.NexoraPreviewRenderer = renderResumeSnapshotInto;

  // Sidebar collapse & mobile drawer
  const shell = document.getElementById("nx-shell");
  const desktopToggle = document.getElementById("nx-sidebar-toggle");
  const mobileToggle = document.getElementById("nx-mobile-menu-btn");

  if (shell && desktopToggle) {
    if (localStorage.getItem("nx_sidebar_collapsed") === "1") {
      shell.classList.add("sidebar-collapsed");
    }
    desktopToggle.addEventListener("click", () => {
      shell.classList.toggle("sidebar-collapsed");
      localStorage.setItem(
        "nx_sidebar_collapsed",
        shell.classList.contains("sidebar-collapsed") ? "1" : "0"
      );
    });
  }

  if (shell && mobileToggle) {
    mobileToggle.addEventListener("click", () => {
      shell.classList.toggle("mobile-nav-open");
    });
  }

  // Confirmation dialogs for destructive actions
  document.querySelectorAll("[data-confirm]").forEach((el) => {
    el.addEventListener("submit", (e) => {
      const msg = el.getAttribute("data-confirm");
      if (msg && !window.confirm(msg)) {
        e.preventDefault();
      }
    });
  });

  // Tailoring Approval Center live preview renderer (renders approved/edited changes dynamically)
  const approvalPreviewEl = document.getElementById("nx-tailoring-live-preview");
  const approvalPreviewDataEl = document.getElementById("nx-tailoring-preview-data");
  if (approvalPreviewEl && approvalPreviewDataEl) {
    try {
      const previewSnapshot = JSON.parse(approvalPreviewDataEl.textContent);
      renderResumeSnapshotInto(approvalPreviewEl, previewSnapshot);
    } catch (_err) {
      // ignore malformed JSON
    }
  }

  // Resume Builder Interactive Controller — Simple Accordion Editor + Overleaf Live Preview
  const builderRoot = document.getElementById("nx-resume-builder");
  if (builderRoot) {
    const saveUrl = builderRoot.dataset.saveUrl;
    const initialDataEl = document.getElementById("nx-resume-initial-data");
    let state = initialDataEl ? JSON.parse(initialDataEl.textContent) : null;

    const statusBadge = document.getElementById("nx-save-status");
    const previewSheet = document.getElementById("nx-resume-preview");
    const titleInput = document.getElementById("nx-resume-title");
    const templateSelect = document.getElementById("nx-template-select");
    const templateStrip = document.getElementById("nx-template-strip");
    const fontSizeSelect = document.getElementById("nx-font-size-select");
    const spacingSelect = document.getElementById("nx-spacing-select");
    const sectionListEl = document.getElementById("nx-sections-editor");
    const sectionPillsEl = document.getElementById("nx-section-pills");

    let autosaveTimer = null;
    let openSectionKey = "experience";
    let showOptionalSections = false;

    if (state && Array.isArray(state.sections)) {
      const expSec = state.sections.find((s) => s.section_key === "experience");
      const hasExp = expSec && expSec.content_json && Array.isArray(expSec.content_json.items) && expSec.content_json.items.length > 0;
      openSectionKey = hasExp ? "experience" : "contact";
      showOptionalSections = state.sections.some((s) => {
        if (!OPTIONAL_SECTION_KEYS.has(s.section_key) || !s.is_visible) return false;
        const c = s.content_json || {};
        return (Array.isArray(c.items) && c.items.length > 0) || Boolean((c.text || "").trim());
      });
    }

    const ITEM_TEMPLATES = {
      education: () => ({ institution: "", degree: "", field_of_study: "", start_date: "", graduation_date: "", gpa: "", coursework: "" }),
      experience: () => ({ company: "", position: "", location: "", start_date: "", end_date: "", responsibilities: "", achievements: "", technologies: "" }),
      projects: () => ({ title: "", description: "", technologies: "", responsibilities: "", outcomes: "", github_url: "", demo_url: "" }),
      certifications: () => ({ name: "", issuer: "", issue_date: "", credential_id: "" }),
      achievements: () => ({ title: "", organization: "", date_label: "", description: "" }),
      publications: () => ({ title: "", organization: "", date_label: "", description: "" }),
      volunteering: () => ({ title: "", organization: "", date_label: "", description: "" }),
    };

    function setSaveStatus(text, cls) {
      if (!statusBadge) return;
      statusBadge.textContent = text;
      statusBadge.className = "nx-badge " + (cls || "nx-badge-neutral");
    }

    let editSeq = 0;

    function getLiveSection(sectionKey) {
      return state && Array.isArray(state.sections)
        ? state.sections.find((s) => s.section_key === sectionKey)
        : null;
    }

    function renderPreview() {
      renderResumeSnapshotInto(previewSheet, state);
    }

    function scheduleAutoSave() {
      editSeq += 1;
      setSaveStatus("Saving...", "nx-badge-warning");
      clearTimeout(autosaveTimer);
      autosaveTimer = setTimeout(() => saveResume(false), 750);
    }

    async function saveResume(createVersion, versionLabel) {
      if (!saveUrl || !state) return;
      const seqAtStart = editSeq;
      setSaveStatus("Saving...", "nx-badge");
      try {
        const resp = await fetch(saveUrl, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCsrfToken(),
          },
          body: JSON.stringify({
            title: state.title,
            template_key: state.template_key,
            font_size: state.font_size,
            spacing: state.spacing,
            sections: state.sections,
            create_version: Boolean(createVersion),
            version_label: versionLabel || "",
          }),
        });
        if (!resp.ok) throw new Error("Save failed");
        const data = await resp.json();
        if (data.snapshot && Array.isArray(data.snapshot.sections)) {
          data.snapshot.sections.forEach((srvSec) => {
            const localSec = getLiveSection(srvSec.section_key);
            if (localSec && !localSec.id && srvSec.id) {
              localSec.id = srvSec.id;
            }
          });
        }
        if (editSeq === seqAtStart) {
          setSaveStatus("Saved (v" + data.current_version_number + ")", "nx-badge-success");
        }
        if (createVersion) {
          window.location.reload();
        }
      } catch (_err) {
        setSaveStatus("Save failed", "nx-badge-error");
      }
    }

    function formatSkillsForInput(content) {
      const c = content || {};
      const groups = c.groups || {};
      const entries = Object.entries(groups).filter(([, vals]) => vals && vals.length);
      if (entries.length > 0) {
        return entries
          .map(([cat, vals]) => {
            const label = cat.replace(/_/g, " ").replace(/\b\w/g, (ch) => ch.toUpperCase());
            return `${label}: ${vals.join(", ")}`;
          })
          .join("\n");
      }
      return (c.items || []).join(", ");
    }

    function parseSkillsInput(rawText) {
      const lines = String(rawText || "").split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
      const groups = {};
      const items = [];
      let hasGroups = false;
      lines.forEach((line) => {
        const colonIdx = line.indexOf(":");
        if (colonIdx > 0 && colonIdx < 36) {
          hasGroups = true;
          const cat = line.slice(0, colonIdx).trim().toLowerCase().replace(/\s+/g, "_");
          const vals = line.slice(colonIdx + 1).split(",").map((s) => s.trim()).filter(Boolean);
          if (vals.length) {
            groups[cat] = vals;
            items.push(...vals);
          }
        } else {
          const vals = line.split(",").map((s) => s.trim()).filter(Boolean);
          items.push(...vals);
        }
      });
      return { items, groups: hasGroups ? groups : {} };
    }

    function summarizeSection(sec) {
      if (!sec.is_visible) return "Hidden";
      const c = sec.content_json || {};
      if (sec.section_key === "contact") {
        return c.full_name ? c.full_name : "Add name & links";
      }
      if (sec.section_key === "summary" || sec.section_key === "additional") {
        const txt = (c.text || "").trim();
        return txt ? txt.slice(0, 48) + (txt.length > 48 ? "…" : "") : "Empty";
      }
      if (sec.section_key === "skills") {
        const count = (c.items || []).length;
        return count ? `${count} skill${count === 1 ? "" : "s"}` : "Empty";
      }
      const n = Array.isArray(c.items) ? c.items.length : 0;
      return n ? `${n} entr${n === 1 ? "y" : "ies"}` : "Empty";
    }

    function renderSectionPills() {
      if (!sectionPillsEl || !state) return;
      state.sections.sort((a, b) => a.display_order - b.display_order);
      const pills = state.sections
        .filter((s) => !OPTIONAL_SECTION_KEYS.has(s.section_key) || showOptionalSections)
        .map((s) => {
          const active = openSectionKey === s.section_key ? "active" : "";
          const hidden = s.is_visible ? "" : "is-hidden";
          return `<button type="button" class="nx-sec-pill ${active} ${hidden}" data-pill-key="${escapeHtml(s.section_key)}">${escapeHtml(s.title.replace("Technical & Professional ", "").replace(" Information", ""))}</button>`;
        })
        .join("");
      const optLabel = showOptionalSections ? "Hide Optional" : "+ More Sections";
      sectionPillsEl.innerHTML = `${pills}<button type="button" class="nx-sec-pill nx-sec-pill-opt" id="nx-toggle-optional">${optLabel}</button>`;

      sectionPillsEl.querySelectorAll("[data-pill-key]").forEach((btn) => {
        btn.addEventListener("click", () => {
          openSectionKey = btn.dataset.pillKey;
          renderSectionPills();
          renderEditorSections();
        });
      });
      const optBtn = document.getElementById("nx-toggle-optional");
      if (optBtn) {
        optBtn.addEventListener("click", () => {
          showOptionalSections = !showOptionalSections;
          if (showOptionalSections && !OPTIONAL_SECTION_KEYS.has(openSectionKey)) {
            openSectionKey = "certifications";
          }
          renderSectionPills();
          renderEditorSections();
        });
      }
    }

    function buildItemFieldsHtml(sectionKey, item, itemIdx) {
      const obj = typeof item === "string" ? { title: item } : (item || {});
      if (sectionKey === "education") {
        return `
          <div class="nx-grid nx-grid-2">
            <div class="nx-form-group"><label class="nx-label">Institution</label><input class="nx-input" placeholder="e.g., State University" data-item-idx="${itemIdx}" data-item-field="institution" value="${escapeHtml(obj.institution || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">Degree</label><input class="nx-input" placeholder="e.g., B.S. / B.Tech" data-item-idx="${itemIdx}" data-item-field="degree" value="${escapeHtml(obj.degree || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">Field of Study</label><input class="nx-input" placeholder="e.g., Computer Science" data-item-idx="${itemIdx}" data-item-field="field_of_study" value="${escapeHtml(obj.field_of_study || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">GPA / Score</label><input class="nx-input" placeholder="e.g., 3.8 / 4.0" data-item-idx="${itemIdx}" data-item-field="gpa" value="${escapeHtml(obj.gpa || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">Start Date</label><input class="nx-input" placeholder="Aug 2021" data-item-idx="${itemIdx}" data-item-field="start_date" value="${escapeHtml(obj.start_date || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">Graduation Date</label><input class="nx-input" placeholder="May 2025" data-item-idx="${itemIdx}" data-item-field="graduation_date" value="${escapeHtml(obj.graduation_date || "")}"></div>
          </div>
          <div class="nx-form-group" style="margin-bottom:0;"><label class="nx-label">Relevant Coursework</label><input class="nx-input" placeholder="e.g., Algorithms, Databases, Distributed Systems" data-item-idx="${itemIdx}" data-item-field="coursework" value="${escapeHtml(obj.coursework || "")}"></div>
        `;
      }
      if (sectionKey === "experience") {
        return `
          <div class="nx-grid nx-grid-2">
            <div class="nx-form-group"><label class="nx-label">Role / Position</label><input class="nx-input" placeholder="e.g., Backend Software Engineer" data-item-idx="${itemIdx}" data-item-field="position" value="${escapeHtml(obj.position || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">Company</label><input class="nx-input" placeholder="e.g., Acme Corp" data-item-idx="${itemIdx}" data-item-field="company" value="${escapeHtml(obj.company || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">Start Date</label><input class="nx-input" placeholder="May 2024" data-item-idx="${itemIdx}" data-item-field="start_date" value="${escapeHtml(obj.start_date || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">End Date</label><input class="nx-input" placeholder="Present" data-item-idx="${itemIdx}" data-item-field="end_date" value="${escapeHtml(obj.end_date || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">Location</label><input class="nx-input" placeholder="Remote / City" data-item-idx="${itemIdx}" data-item-field="location" value="${escapeHtml(obj.location || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">Tech Stack (optional)</label><input class="nx-input" placeholder="Python, Flask, PostgreSQL" data-item-idx="${itemIdx}" data-item-field="technologies" value="${escapeHtml(obj.technologies || "")}"></div>
          </div>
          <div class="nx-form-group"><label class="nx-label">Bullet Points (one per line)</label><textarea class="nx-textarea" placeholder="Built REST APIs with Flask, reducing latency by 35%&#10;Automated CI test coverage with pytest" data-item-idx="${itemIdx}" data-item-field="responsibilities">${escapeHtml(obj.responsibilities || "")}</textarea></div>
          <div class="nx-form-group" style="margin-bottom:0;"><label class="nx-label">Extra Achievements (optional, one per line)</label><textarea class="nx-textarea" style="min-height:52px;" placeholder="Won internal hackathon for observability tooling" data-item-idx="${itemIdx}" data-item-field="achievements">${escapeHtml(obj.achievements || "")}</textarea></div>
        `;
      }
      if (sectionKey === "projects") {
        return `
          <div class="nx-grid nx-grid-2">
            <div class="nx-form-group"><label class="nx-label">Project Title</label><input class="nx-input" placeholder="e.g., Distributed Task Queue" data-item-idx="${itemIdx}" data-item-field="title" value="${escapeHtml(obj.title || "")}"></div>
            <div class="nx-form-group"><label class="nx-label">Technologies</label><input class="nx-input" placeholder="Python, Redis, Docker" data-item-idx="${itemIdx}" data-item-field="technologies" value="${escapeHtml(obj.technologies || "")}"></div>
          </div>
          <div class="nx-form-group"><label class="nx-label">Summary / Bullet Points (one per line)</label><textarea class="nx-textarea" style="min-height:70px;" placeholder="Designed a fault-tolerant job scheduler processing 5k tasks/min" data-item-idx="${itemIdx}" data-item-field="responsibilities">${escapeHtml(obj.responsibilities || obj.description || "")}</textarea></div>
          <div class="nx-grid nx-grid-2">
            <div class="nx-form-group" style="margin-bottom:0;"><label class="nx-label">GitHub URL</label><input class="nx-input" placeholder="github.com/user/repo" data-item-idx="${itemIdx}" data-item-field="github_url" value="${escapeHtml(obj.github_url || "")}"></div>
            <div class="nx-form-group" style="margin-bottom:0;"><label class="nx-label">Live / Demo URL</label><input class="nx-input" placeholder="project.example.com" data-item-idx="${itemIdx}" data-item-field="demo_url" value="${escapeHtml(obj.demo_url || "")}"></div>
          </div>
        `;
      }
      if (sectionKey === "certifications") {
        return `
          <div class="nx-grid nx-grid-3">
            <div class="nx-form-group" style="margin-bottom:0;"><label class="nx-label">Certificate Name</label><input class="nx-input" data-item-idx="${itemIdx}" data-item-field="name" value="${escapeHtml(obj.name || "")}"></div>
            <div class="nx-form-group" style="margin-bottom:0;"><label class="nx-label">Issuer</label><input class="nx-input" data-item-idx="${itemIdx}" data-item-field="issuer" value="${escapeHtml(obj.issuer || "")}"></div>
            <div class="nx-form-group" style="margin-bottom:0;"><label class="nx-label">Date</label><input class="nx-input" data-item-idx="${itemIdx}" data-item-field="issue_date" value="${escapeHtml(obj.issue_date || "")}"></div>
          </div>
        `;
      }
      return `
        <div class="nx-grid nx-grid-3">
          <div class="nx-form-group"><label class="nx-label">Title</label><input class="nx-input" data-item-idx="${itemIdx}" data-item-field="title" value="${escapeHtml(obj.title || obj.name || "")}"></div>
          <div class="nx-form-group"><label class="nx-label">Organization</label><input class="nx-input" data-item-idx="${itemIdx}" data-item-field="organization" value="${escapeHtml(obj.organization || "")}"></div>
          <div class="nx-form-group"><label class="nx-label">Date</label><input class="nx-input" data-item-idx="${itemIdx}" data-item-field="date_label" value="${escapeHtml(obj.date_label || "")}"></div>
        </div>
        <div class="nx-form-group" style="margin-bottom:0;"><label class="nx-label">Description</label><input class="nx-input" data-item-idx="${itemIdx}" data-item-field="description" value="${escapeHtml(obj.description || "")}"></div>
      `;
    }

    function renderEditorSections() {
      if (!sectionListEl || !state) return;
      state.sections.sort((a, b) => a.display_order - b.display_order);
      sectionListEl.innerHTML = "";

      state.sections.forEach((sec, idx) => {
        if (OPTIONAL_SECTION_KEYS.has(sec.section_key) && !showOptionalSections) {
          return;
        }
        const isOpen = openSectionKey === sec.section_key;
        const card = document.createElement("div");
        card.className = `nx-card nx-acc-card ${isOpen ? "is-open" : ""}`;

        let bodyHtml = "";
        const c = sec.content_json || {};

        if (isOpen) {
          if (sec.section_key === "contact") {
            bodyHtml = `
              <div class="nx-grid nx-grid-2">
                <div class="nx-form-group"><label class="nx-label">Full Name</label><input class="nx-input" data-field="full_name" value="${escapeHtml(c.full_name || "")}"></div>
                <div class="nx-form-group"><label class="nx-label">Target Headline (optional)</label><input class="nx-input" placeholder="e.g., Backend Software Engineer" data-field="headline" value="${escapeHtml(c.headline || "")}"></div>
                <div class="nx-form-group"><label class="nx-label">Email</label><input class="nx-input" data-field="email" value="${escapeHtml(c.email || "")}"></div>
                <div class="nx-form-group"><label class="nx-label">Phone</label><input class="nx-input" data-field="phone" value="${escapeHtml(c.phone || "")}"></div>
                <div class="nx-form-group"><label class="nx-label">Location</label><input class="nx-input" placeholder="City, Country" data-field="location" value="${escapeHtml(c.location || "")}"></div>
                <div class="nx-form-group"><label class="nx-label">LinkedIn</label><input class="nx-input" placeholder="linkedin.com/in/username" data-field="linkedin_url" value="${escapeHtml(c.linkedin_url || "")}"></div>
                <div class="nx-form-group"><label class="nx-label">GitHub</label><input class="nx-input" placeholder="github.com/username" data-field="github_url" value="${escapeHtml(c.github_url || "")}"></div>
                <div class="nx-form-group"><label class="nx-label">Portfolio</label><input class="nx-input" placeholder="yoursite.dev" data-field="portfolio_url" value="${escapeHtml(c.portfolio_url || "")}"></div>
              </div>`;
          } else if (sec.section_key === "summary" || sec.section_key === "additional") {
            bodyHtml = `<div class="nx-form-group" style="margin-bottom:0;"><label class="nx-label">Summary Text</label>
              <textarea class="nx-textarea" placeholder="2–3 concise sentences highlighting your experience, stack, and measurable impact." data-field="text">${escapeHtml(c.text || "")}</textarea></div>`;
          } else if (sec.section_key === "skills") {
            const skillText = formatSkillsForInput(c);
            bodyHtml = `<div class="nx-form-group" style="margin-bottom:0;">
              <label class="nx-label">Skills (comma-separated, or <code>Category: skill1, skill2</code> per line for Overleaf style)</label>
              <textarea class="nx-textarea" data-field="skills_smart" style="min-height:82px" placeholder="Languages: Python, SQL, JavaScript&#10;Frameworks: Flask, React&#10;Tools: Docker, Git">${escapeHtml(skillText)}</textarea>
            </div>`;
          } else {
            const items = Array.isArray(c.items) ? c.items : [];
            bodyHtml = items.map((item, itemIdx) => `
              <div class="nx-item-box">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                  <span style="font-size:12.5px;font-weight:700;color:var(--nx-navy);">Entry #${itemIdx + 1}</span>
                  <div style="display:flex;gap:4px;">
                    <button type="button" class="nx-btn nx-btn-outline nx-btn-sm" data-item-move="up" data-item-idx="${itemIdx}" ${itemIdx === 0 ? "disabled" : ""}>↑</button>
                    <button type="button" class="nx-btn nx-btn-outline nx-btn-sm" data-item-move="down" data-item-idx="${itemIdx}" ${itemIdx === items.length - 1 ? "disabled" : ""}>↓</button>
                    <button type="button" class="nx-btn nx-btn-outline nx-btn-sm" style="color:var(--nx-error);" data-item-remove="${itemIdx}">Remove</button>
                  </div>
                </div>
                ${buildItemFieldsHtml(sec.section_key, item, itemIdx)}
              </div>
            `).join("");
            bodyHtml += `<button type="button" class="nx-btn nx-btn-primary nx-btn-sm" data-item-add>+ Add Entry</button>`;
          }
        }

        card.innerHTML = `
          <div class="nx-acc-head" data-acc-toggle>
            <div style="display:flex;align-items:center;gap:10px;min-width:0;flex:1;">
              <span class="nx-acc-chevron">${isOpen ? "▾" : "▸"}</span>
              <strong style="color:var(--nx-navy);">${escapeHtml(sec.title)}</strong>
              <span class="nx-acc-summary">${escapeHtml(summarizeSection(sec))}</span>
            </div>
            <div style="display:flex;gap:6px;align-items:center;" onclick="event.stopPropagation()">
              <label style="font-size:12px;color:var(--nx-muted);display:inline-flex;align-items:center;gap:4px;cursor:pointer;">
                <input type="checkbox" data-toggle-visible ${sec.is_visible ? "checked" : ""}> Show
              </label>
              <button type="button" class="nx-btn nx-btn-outline nx-btn-sm" data-move="up" title="Move section up" ${idx === 0 ? "disabled" : ""}>↑</button>
              <button type="button" class="nx-btn nx-btn-outline nx-btn-sm" data-move="down" title="Move section down" ${idx === state.sections.length - 1 ? "disabled" : ""}>↓</button>
            </div>
          </div>
          ${isOpen ? `<div class="nx-acc-body">${bodyHtml}</div>` : ""}
        `;

        const secKey = sec.section_key;

        card.querySelector("[data-acc-toggle]").addEventListener("click", () => {
          openSectionKey = isOpen ? "" : secKey;
          renderSectionPills();
          renderEditorSections();
        });

        card.querySelector("[data-toggle-visible]").addEventListener("change", (e) => {
          const liveSec = getLiveSection(secKey);
          if (!liveSec) return;
          liveSec.is_visible = e.target.checked;
          renderSectionPills();
          renderPreview();
          scheduleAutoSave();
        });

        card.querySelectorAll("[data-move]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const liveSec = getLiveSection(secKey);
            if (!liveSec) return;
            const dir = btn.dataset.move === "up" ? -1 : 1;
            const targetIdx = idx + dir;
            if (targetIdx < 0 || targetIdx >= state.sections.length) return;
            const swap = state.sections[targetIdx];
            const tmpOrder = liveSec.display_order;
            liveSec.display_order = swap.display_order;
            swap.display_order = tmpOrder;
            renderSectionPills();
            renderEditorSections();
            renderPreview();
            scheduleAutoSave();
          });
        });

        card.querySelectorAll("[data-field]").forEach((input) => {
          input.addEventListener("input", () => {
            const liveSec = getLiveSection(secKey);
            if (!liveSec) return;
            const f = input.dataset.field;
            if (f === "skills_smart") {
              liveSec.content_json = parseSkillsInput(input.value);
            } else {
              liveSec.content_json = liveSec.content_json || {};
              liveSec.content_json[f] = input.value;
            }
            renderPreview();
            scheduleAutoSave();
          });
        });

        card.querySelectorAll("[data-item-field]").forEach((input) => {
          input.addEventListener("input", () => {
            const liveSec = getLiveSection(secKey);
            if (!liveSec) return;
            const itemIdx = parseInt(input.dataset.itemIdx, 10);
            const field = input.dataset.itemField;
            liveSec.content_json = liveSec.content_json || {};
            liveSec.content_json.items = Array.isArray(liveSec.content_json.items) ? liveSec.content_json.items : [];
            if (typeof liveSec.content_json.items[itemIdx] === "string") {
              liveSec.content_json.items[itemIdx] = { title: liveSec.content_json.items[itemIdx] };
            }
            liveSec.content_json.items[itemIdx][field] = input.value;
            if (secKey === "projects" && field === "responsibilities") {
              liveSec.content_json.items[itemIdx].description = "";
            }
            renderPreview();
            scheduleAutoSave();
          });
        });

        const addBtn = card.querySelector("[data-item-add]");
        if (addBtn) {
          addBtn.addEventListener("click", () => {
            const liveSec = getLiveSection(secKey);
            if (!liveSec) return;
            liveSec.content_json = liveSec.content_json || {};
            liveSec.content_json.items = Array.isArray(liveSec.content_json.items) ? liveSec.content_json.items : [];
            const factory = ITEM_TEMPLATES[secKey] || (() => ({ title: "", organization: "", date_label: "", description: "" }));
            liveSec.content_json.items.push(factory());
            liveSec.is_visible = true;
            renderSectionPills();
            renderEditorSections();
            renderPreview();
            scheduleAutoSave();
          });
        }

        card.querySelectorAll("[data-item-remove]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const liveSec = getLiveSection(secKey);
            if (!liveSec || !Array.isArray(liveSec.content_json?.items)) return;
            const itemIdx = parseInt(btn.dataset.itemRemove, 10);
            liveSec.content_json.items.splice(itemIdx, 1);
            renderSectionPills();
            renderEditorSections();
            renderPreview();
            scheduleAutoSave();
          });
        });

        card.querySelectorAll("[data-item-move]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const liveSec = getLiveSection(secKey);
            if (!liveSec || !Array.isArray(liveSec.content_json?.items)) return;
            const itemIdx = parseInt(btn.dataset.itemIdx, 10);
            const dir = btn.dataset.itemMove === "up" ? -1 : 1;
            const targetIdx = itemIdx + dir;
            const arr = liveSec.content_json.items || [];
            if (targetIdx < 0 || targetIdx >= arr.length) return;
            const tmp = arr[targetIdx];
            arr[targetIdx] = arr[itemIdx];
            arr[itemIdx] = tmp;
            renderEditorSections();
            renderPreview();
            scheduleAutoSave();
          });
        });

        sectionListEl.appendChild(card);
      });
    }

    if (state) {
      if (titleInput) {
        titleInput.addEventListener("input", () => {
          state.title = titleInput.value;
          renderPreview();
          scheduleAutoSave();
        });
      }
      if (templateSelect) {
        templateSelect.addEventListener("change", () => {
          state.template_key = templateSelect.value;
          if (templateStrip) {
            templateStrip.querySelectorAll("[data-template-pick]").forEach((el) => {
              el.classList.toggle("active", el.dataset.templatePick === state.template_key);
            });
          }
          renderPreview();
          scheduleAutoSave();
        });
      }
      if (templateStrip) {
        templateStrip.querySelectorAll("[data-template-pick]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const tplKey = btn.dataset.templatePick;
            state.template_key = tplKey;
            if (templateSelect) templateSelect.value = tplKey;
            templateStrip.querySelectorAll("[data-template-pick]").forEach((el) => {
              el.classList.toggle("active", el.dataset.templatePick === tplKey);
            });
            renderPreview();
            scheduleAutoSave();
          });
        });
      }
      if (fontSizeSelect) {
        fontSizeSelect.addEventListener("change", () => {
          state.font_size = fontSizeSelect.value;
          renderPreview();
          scheduleAutoSave();
        });
      }
      if (spacingSelect) {
        spacingSelect.addEventListener("change", () => {
          state.spacing = spacingSelect.value;
          renderPreview();
          scheduleAutoSave();
        });
      }

      const saveManualBtn = document.getElementById("nx-manual-save-btn");
      if (saveManualBtn) {
        saveManualBtn.addEventListener("click", () => saveResume(false));
      }
      const saveVersionBtn = document.getElementById("nx-save-version-btn");
      if (saveVersionBtn) {
        saveVersionBtn.addEventListener("click", () => {
          const label = window.prompt("Label for this resume version snapshot:", "Updated Version");
          if (label !== null) saveResume(true, label);
        });
      }

      renderSectionPills();
      renderEditorSections();
      renderPreview();
    }
  }
})();
