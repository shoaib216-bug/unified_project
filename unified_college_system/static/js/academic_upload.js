document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('upload-form');
    const previewTable = document.getElementById('preview-table');
    const previewArea = document.getElementById('preview-area');
    const btnCommit = document.getElementById('btn-commit');
    const toggleEdit = document.getElementById('toggle-edit');
    const status = document.getElementById('status');

    let previewJSON = null;
    let editMode = false;

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        status.innerHTML = '<span class="text-info"><i class="fas fa-spinner fa-spin"></i> Analyzing Spreadsheet...</span>';

        try {
            const fd = new FormData(form);
            const res = await fetch('/academic/api/uploads/preview', { method: 'POST', body: fd });
            const data = await res.json();
            console.log("PREVIEW JSON:", data);

            if (data.error) {
                status.innerHTML = `<span class="text-danger">${data.error}</span>`;
            } else {
                previewJSON = data;
                renderPreview();
                previewArea.style.display = 'block';
                status.innerHTML = '<span class="text-success">Preview Loaded Successfully</span>';
            }
        } catch (err) {
            status.innerHTML = '<span class="text-danger">Communication failed.</span>';
        }
    });

    function renderPreview() {
        if (!previewJSON) return;
        previewTable.innerHTML = '';
        const data = previewJSON;

        const table = document.createElement('table');
        table.className = 'table table-bordered align-middle small text-center';

        // 1. Build Header
        // inside renderPreview(), header construction
        let headHtml = `<thead class="table-dark"><tr><th>PIN</th><th>Name</th><th>Attendance</th>`;
        data.subject_cols.forEach(sc => {
            // show "Name (CODE)" as two lines if possible
            const m = sc.match(/\((.*?)\)/);
            let name = sc;
            let codeHtml = '';
            if (m) {
                name = sc.replace(/\s*\(.*?\)\s*/, '').trim();
                codeHtml = `<br/><small class="text-muted">${m[0]}</small>`;
            }
            headHtml += `<th class="text-start">${name}${codeHtml}</th>`;
        });
        data.meta_cols.forEach(mc => headHtml += `<th>${mc}</th>`);
        headHtml += `<th>Status</th></tr></thead>`;
        table.innerHTML = headHtml;
        // 2. Build Body
        const tbody = document.createElement('tbody');
        data.preview_rows.forEach((row, rIdx) => {
            const tr = document.createElement('tr');
            let rowHtml = `<td class="fw-bold">${row.pin}</td><td class="text-start">${row.name}</td><td>${row.attendance}</td>`;

            // Subject Marks (The Exact Feature Request)
            data.subject_cols.forEach(sc => {
                const subj = row.subjects.find(s => s.column_name === sc);
                if (editMode) {
                    rowHtml += `<td><input type="text" class="form-control form-control-sm text-center" value="${subj ? subj.display : ''}" onchange="updateCell(${rIdx}, '${sc}', this.value)"></td>`;
                } else {
                    rowHtml += `<td>
                        <div class="fw-bold text-primary">${subj ? subj.display : '-'}</div>
                        <div class="text-muted border-top mt-1" style="font-size:0.7rem; line-height:1.2;">
                            Score: ${subj ? subj.score : 0} | mid_fail: ${subj ? subj.mid_fail : 'false'} | backlog: ${subj ? subj.backlog : 'false'}
                        </div>
                    </td>`;
                }
            });

            // Metadata Columns (SGPA, CGPA etc.)
            data.meta_cols.forEach(mc => {
                const val = row.meta[mc] || '-';
                rowHtml += `<td class="fw-bold bg-light">${val}</td>`;
            });

            // Error Cell
            const hasErr = row.row_errors.length > 0;
            rowHtml += `<td>${hasErr ? `<span class="text-danger">${row.row_errors[0]}</span>` : '<span class="text-success">OK</span>'}</td>`;

            tr.innerHTML = rowHtml;
            tbody.appendChild(tr);
        });

        table.appendChild(tbody);
        previewTable.appendChild(table);
    }

    window.updateCell = (rIdx, colName, newVal) => {
        const row = previewJSON.preview_rows[rIdx];
        const subj = row.subjects.find(s => s.column_name === colName);
        if (subj) {
            subj.display = newVal;
            const p = newVal.split('/').map(v => v.trim());
            subj.m1 = parseFloat(p[0]) || 0;
            subj.m2 = parseFloat(p[1]) || 0;
            subj.int = parseFloat(p[2]) || 0;
            subj.end = parseFloat(p[3]) || 0;
            subj.score = subj.m1 + subj.m2 + subj.int + subj.end;
            subj.mid_fail = (subj.m1 < 7 || subj.m2 < 7) ? "true" : "false";
            subj.backlog = (subj.score < 40) ? "true" : "false";
        }
    };

    toggleEdit.addEventListener('click', () => {
        editMode = !editMode;
        toggleEdit.textContent = editMode ? "Save View" : "Edit Marks";
        renderPreview();
    });

    btnCommit.addEventListener('click', async () => {
        if (!previewJSON) return;
        btnCommit.disabled = true;
        btnCommit.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';

        const res = await fetch('/academic/api/uploads/commit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(previewJSON)
        });
        const result = await res.json();
        if (result.success) {
            alert(`Success! Saved ${result.committed} marks.`);
            window.location.reload();
        } else {
            btnCommit.disabled = false;
        }
    });
});