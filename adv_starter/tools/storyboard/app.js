(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const el = (tag, className, value) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (value !== undefined) node.textContent = String(value);
    return node;
  };
  let data;
  let selectedId = null;
  let dirty = false;
  let fieldId = 0;

  function validate(candidate) {
    if (!candidate || candidate.version !== 1 || typeof candidate.title !== 'string' || !Array.isArray(candidate.nodes)) throw new Error('This is not a version 1 storyboard.');
    const seen = new Set();
    function visit(nodes) {
      for (const node of nodes) {
        if (!node || typeof node.id !== 'string' || !node.id || seen.has(node.id) || typeof node.title !== 'string') throw new Error('Every entry needs a unique ID and title.');
        seen.add(node.id);
        if (node.children !== undefined && !Array.isArray(node.children)) throw new Error('Children must be a list.');
        if (node.actions !== undefined && !Array.isArray(node.actions)) throw new Error('Actions must be a list.');
        if (node.assets !== undefined && !Array.isArray(node.assets)) throw new Error('Assets must be a list.');
        if (node.questions !== undefined && !Array.isArray(node.questions)) throw new Error('Questions must be a list.');
        if (node.depends_on !== undefined && !Array.isArray(node.depends_on)) throw new Error('Dependencies must be a list.');
        if (node.children) visit(node.children);
      }
    }
    visit(candidate.nodes);
    if (candidate.open_questions !== undefined && !Array.isArray(candidate.open_questions)) throw new Error('Open questions must be a list.');
    if (candidate.writing_language !== undefined && typeof candidate.writing_language !== 'string') throw new Error('Writing language must be text.');
    if (candidate.target_languages !== undefined && (!Array.isArray(candidate.target_languages) || candidate.target_languages.some(value => typeof value !== 'string'))) throw new Error('Target languages must be a list of text values.');
    if (candidate.art_direction !== undefined && (typeof candidate.art_direction !== 'object' || Array.isArray(candidate.art_direction) || Object.values(candidate.art_direction).some(value => typeof value !== 'string'))) throw new Error('Style guide entries must be text.');
    if (candidate.asset_mode !== undefined && !['generate', 'handoff', 'undecided'].includes(candidate.asset_mode)) throw new Error('Asset choice must be generate, handoff or undecided.');
    return candidate;
  }

  function walk(nodes, fn, path = []) {
    for (const node of nodes) {
      const next = [...path, node.title];
      fn(node, next);
      walk(node.children || [], fn, next);
    }
  }
  function byId(id) {
    let found = null;
    walk(data.nodes, (node, path) => { if (node.id === id) found = {node, path}; });
    return found;
  }
  function announce(message) { $('announcement').textContent = message; }
  function changed(node) {
    dirty = true;
    if (node && node.status === 'approved') {
      node.status = 'proposed';
      $('status').value = 'proposed';
      announce('This entry has changed and is proposed again.');
    }
    updateDots();
  }
  function updateDots() {
    document.querySelectorAll('[data-node-status]').forEach(dot => {
      const match = byId(dot.dataset.nodeStatus);
      if (match) { dot.className = 'status-dot ' + (match.node.status || 'proposed'); dot.title = match.node.status || 'proposed'; }
    });
    // Production progress is shown apart from design approval (the dot).
    const marks = {in_progress: ['▶', 'In production'], blocked: ['!', 'Production blocked'], complete: ['✓', 'Built']};
    document.querySelectorAll('[data-node-production]').forEach(mark => {
      const match = byId(mark.dataset.nodeProduction); const state = match && marks[match.node.production_status];
      mark.className = 'prod-mark' + (state ? ' ' + match.node.production_status : ''); mark.textContent = state ? state[0] : ''; mark.title = state ? state[1] : '';
      if (state) mark.setAttribute('aria-label', state[1]); else mark.removeAttribute('aria-label');
    });
    const summary = $('production-summary');
    if (summary) {
      const counts = {in_progress: 0, blocked: 0, complete: 0}; let planned = 0;
      walk(data.nodes, n => { if (counts[n.production_status] !== undefined) counts[n.production_status]++; planned += (n.assets || []).filter(a => a.status === 'planned').length; });
      summary.textContent = 'Production: ' + counts.complete + ' built, ' + counts.in_progress + ' in progress, ' + counts.blocked + ' blocked; ' + planned + ' planned files';
      summary.hidden = !(counts.complete + counts.in_progress + counts.blocked + planned);
    }
  }
  function allText(node) {
    return [node.title, node.type, node.source, node.description, node.prompt, node.notes, node.sound && node.sound.prompt, node.sound && node.sound.file, ...(node.questions || []), ...(node.actions || []).flatMap(a => [a.verb, a.text, a.outcome])].filter(Boolean).join(' ').toLowerCase();
  }
  function hasMatch(node, query) {
    return !query || allText(node).includes(query) || (node.children || []).some(child => hasMatch(child, query));
  }
  function renderTree() {
    const tree = $('tree'); tree.replaceChildren();
    const query = $('search').value.trim().toLowerCase();
    let total = 0; walk(data.nodes, () => total++);
    $('count').textContent = total + (total === 1 ? ' item' : ' items');
    function branch(nodes) {
      const list = el('ul');
      for (const node of nodes) {
        if (!hasMatch(node, query)) continue;
        const li = el('li'); const hasChildren = (node.children || []).length > 0;
        const wrapper = hasChildren ? el('details') : null;
        if (wrapper) wrapper.open = Boolean(query) || selectedId === node.id || (node.children || []).some(child => selectedId && (child.id === selectedId || contains(child, selectedId)));
        const button = hasChildren ? el('summary') : el('button', 'leaf');
        if (!hasChildren) button.type = 'button';
        if (node.id === selectedId) button.classList.add('active');
        const name = el('span', 'tree-label', node.title); name.dataset.nodeLabel = node.id; button.append(name);
        const prod = el('span', 'prod-mark'); prod.dataset.nodeProduction = node.id; button.append(prod);
        const dot = el('span', 'status-dot ' + (node.status || 'proposed')); dot.dataset.nodeStatus = node.id; dot.title = node.status || 'proposed'; button.append(dot);
        button.addEventListener('click', () => select(node.id));
        if (wrapper) { wrapper.append(button, branch(node.children)); li.append(wrapper); } else li.append(button);
        list.append(li);
      }
      return list;
    }
    const result = branch(data.nodes); tree.append(result);
    $('empty-tree').hidden = result.children.length !== 0;
    updateDots();
  }
  function contains(node, id) { return node.id === id || (node.children || []).some(child => contains(child, id)); }
  function editable(parent, title, hint, initial, onChange, single = false) {
    const section = el('section', 'field');
    const heading = el('h3', '', title); const id = 'field-' + (++fieldId); heading.id = id + '-label'; section.append(heading);
    if (hint) section.append(el('p', '', hint));
    const input = el(single ? 'input' : 'textarea');
    if (single) input.type = 'text'; else input.rows = 4;
    input.setAttribute('aria-labelledby', heading.id); input.value = initial || '';
    input.addEventListener('input', () => onChange(input.value));
    section.append(input); parent.append(section); return input;
  }
  function select(id) {
    const found = byId(id); if (!found) return;
    selectedId = id; const node = found.node;
    $('empty-detail').hidden = true; $('detail').hidden = false;
    $('detail-title').textContent = node.title;
    $('detail-path').textContent = found.path.slice(0, -1).join(' / ') || 'STORY';
    $('detail-kind').textContent = node.type || 'Detail';
    $('status').value = ['proposed','approved','open'].includes(node.status) ? node.status : 'proposed';
    $('status').onchange = () => { node.status = $('status').value; dirty = true; updateDots(); announce('Status changed to ' + node.status + '.'); };
    $('notes').value = node.review_notes || '';
    $('notes').oninput = () => { node.review_notes = $('notes').value; changed(node); };
    const content = $('detail-content'); content.replaceChildren(); fieldId = 0;
    if ((node.children || []).length) {
      const approve = el('button', 'button button-quiet', 'Approve this section and its contents');
      approve.type = 'button';
      approve.addEventListener('click', () => {
        const section = []; const collect = n => { section.push(n); (n.children || []).forEach(collect); }; collect(node);
        if (section.some(n => (n.questions || []).length || (n.review_notes || '').trim())) { alert('Resolve open questions and review notes in this section before approving it.'); return; }
        if (!window.confirm('Approve this section and all ' + section.length + ' entries it contains? Dependencies elsewhere are not included.')) return;
        section.forEach(n => { n.status = 'approved'; }); $('status').value = 'approved'; dirty = true; updateDots(); announce('Section approved. Dependencies elsewhere still need review.');
      });
      content.append(approve);
    }
    editable(content, 'Title', 'The name shown in the outline.', node.title, value => {
      node.title = value; $('detail-title').textContent = value;
      document.querySelectorAll('[data-node-label]').forEach(label => { if (label.dataset.nodeLabel === node.id) label.textContent = value; }); changed(node);
    }, true);
    for (const [key, title, hint] of [
      ['source', 'Source passage', 'Chapter and line references or PDF pages; distinguish quoted and adapted wording in the design notes.'],
      ['description', 'Description', 'What happens, what the player discovers, or what this item represents.'],
      ['notes', 'Design notes', 'Source attribution and adaptation details for the maker.'],
      ['prompt', 'Artwork direction', 'Description to give the artist. Keep readable text separate from the image.']
    ]) editable(content, title, hint, node[key], value => { node[key] = value; changed(node); });

    if (node.type === 'puzzle' || node.type === 'minigame') {
      if (!node.puzzle) node.puzzle = {};
      for (const [key, title] of [['goal','Player goal'],['clues','Clues and where they appear'],['solution','Solution and actions'],['feedback','Feedback and hints'],['recovery','Wrong actions and recovery'],['consequence','Outcome and later consequences']]) {
        editable(content, title, 'Describe the proposed puzzle clearly for review.', node.puzzle[key], value => { node.puzzle[key] = value; changed(node); });
      }
    }
    const soundBox = el('section', 'field'); soundBox.append(el('h3', '', 'Sound cue'), el('p', '', 'Music, a sting, ambience or an effect for this entry, tied to its passage (see Source passage).'));
    function renderSound() {
      soundBox.querySelectorAll('.sound-body').forEach(n => n.remove());
      const body = el('div', 'sound-body');
      if (!node.sound) {
        const add = el('button', '', 'Add a sound cue'); add.type = 'button';
        add.addEventListener('click', () => { node.sound = {kind: 'effect', file: '', plays: '', prompt: ''}; changed(node); renderSound(); });
        body.append(add); soundBox.append(body); return;
      }
      const kindLabel = el('label', '', 'Kind'); const kind = el('select');
      for (const [value, title] of [['music','Music (a looping piece)'],['sting','Sting (a few seconds, ends in silence)'],['ambience','Ambience (a room loop)'],['effect','Effect (on a line or action)']]) { const o = el('option', '', title); o.value = value; kind.append(o); }
      kind.value = node.sound.kind || 'effect'; kind.addEventListener('change', () => { node.sound.kind = kind.value; changed(node); }); kindLabel.append(kind); body.append(kindLabel);
      for (const [key, title] of [['file','File name (no extension, e.g. sfx-steam-whistle)'],['plays','Where and when it plays'],['length','Length'],['prompt','Prompt for the generator'],['notes','Notes']]) {
        const label = el('label', '', title); const input = el(key === 'prompt' || key === 'notes' ? 'textarea' : 'input'); input.value = node.sound[key] || '';
        input.addEventListener('input', () => { if (input.value.trim()) node.sound[key] = input.value; else delete node.sound[key]; changed(node); }); label.append(input); body.append(label);
      }
      const loopLabel = el('label', '', 'Loops seamlessly '); const loop = el('input'); loop.type = 'checkbox'; loop.checked = !!node.sound.loop;
      loop.addEventListener('change', () => { node.sound.loop = loop.checked; changed(node); }); loopLabel.append(loop); body.append(loopLabel);
      const remove = el('button', '', 'Remove the sound cue'); remove.type = 'button';
      remove.addEventListener('click', () => { delete node.sound; changed(node); renderSound(); }); body.append(remove);
      soundBox.append(body);
    }
    renderSound(); content.append(soundBox);

    const production = el('section', 'field'); production.append(el('h3', '', 'Production progress'), el('p', '', 'Track implementation separately from design approval.'));
    const progress = el('select'); progress.setAttribute('aria-label', 'Production status');
    for (const [value, title] of [['not_started','Not started'],['in_progress','In progress'],['blocked','Blocked'],['complete','Complete']]) { const option=el('option','',title); option.value=value; progress.append(option); }
    progress.value=node.production_status || 'not_started'; progress.addEventListener('change', () => { node.production_status=progress.value; dirty=true; updateDots(); }); production.append(progress); content.append(production);
    editable(content, 'Production notes', 'Record actual progress, blockers and checks.', node.production_notes, value => { node.production_notes=value; dirty=true; });
    const assets = el('section', 'field'); assets.append(el('h3', '', 'Production files'), el('p', '', 'Add planned placeholders and link files once they exist. Paths are project-relative.'));
    const assetList = el('div'); assets.append(assetList);
    function safeAssetPath(path) { return typeof path === 'string' && path && !path.includes('\\') && !path.includes(':') && !path.startsWith('/') && path.split('/').every(part => part && part !== '.' && part !== '..'); }
    function renderAssets() {
      assetList.replaceChildren();
      (node.assets || []).forEach((asset, i) => {
        const card = el('div', 'action-card'); const label = el('label', '', 'File label'); const name = el('input'); name.value = asset.label || ''; label.append(name);
        name.addEventListener('input', () => { asset.label = name.value; dirty=true; });
        const stateLabel = el('label', '', 'Availability'); const state = el('select'); for (const [value,title] of [['planned','Planned'],['available','Available']]) { const option=el('option','',title); option.value=value; state.append(option); } state.value=asset.status || 'available'; stateLabel.append(state);
        const pathLabel = el('label', '', 'Project-relative path'); const path = el('input'); path.value = asset.path || ''; pathLabel.append(path);
        const link = el('a', 'link-button', 'Open file'); link.target = '_blank'; link.rel = 'noopener';
        const updateLink = () => { if ((asset.status || 'available') === 'available' && safeAssetPath(asset.path)) { link.href = '../' + asset.path.split('/').map(encodeURIComponent).join('/'); link.hidden = false; } else { link.removeAttribute('href'); link.hidden = true; } };
        path.addEventListener('input', () => { asset.path = path.value; dirty=true; updateLink(); }); state.addEventListener('change', () => { asset.status=state.value; dirty=true; updateLink(); }); updateLink();
        const remove = el('button','link-button remove','Remove file'); remove.type = 'button'; remove.addEventListener('click', () => { node.assets.splice(i,1); dirty=true; renderAssets(); });
        card.append(label, stateLabel, pathLabel, link, remove); assetList.append(card);
      });
    }
    const addAsset = el('button', 'link-button', '+ Add file'); addAsset.type = 'button'; addAsset.addEventListener('click', () => { if (!node.assets) node.assets = []; node.assets.push({label:'', path:'', kind:'', status:'planned'}); dirty=true; renderAssets(); });
    assets.append(addAsset); content.append(assets); renderAssets();

    const actions = el('section', 'field'); actions.append(el('h3', '', 'Actions and responses'), el('p', '', 'What the player does, what appears, and what happens next.'));
    const actionList = el('div'); actions.append(actionList);
    function renderActions() {
      actionList.replaceChildren();
      (node.actions || []).forEach((action, i) => {
        const card = el('div', 'action-card'); const grid = el('div', 'action-grid');
        for (const [key, title] of [['verb','Action'],['outcome','Outcome']]) {
          const wrap = el('div'); const label = el('label', '', title); const input = el('input'); input.type='text'; input.value=action[key] || ''; input.id='action-'+i+'-'+key; label.htmlFor=input.id;
          input.addEventListener('input', () => { action[key]=input.value; changed(node); }); wrap.append(label,input); grid.append(wrap);
        }
        card.append(grid);
        if (action.origin) { const badge = el('p', 'muted', 'Wording: ' + action.origin + (action.anchor ? ' \u2014 \u201c' + action.anchor + '\u201d' : '')); badge.title = 'original = the book\'s words (verified by source-cite.py); adapted = changed; new = written for the game'; card.append(badge); }
        const label=el('label', '', 'Player-facing text'); label.htmlFor='action-'+i+'-text'; const text=el('textarea'); text.id=label.htmlFor; text.rows=3; text.value=action.text || ''; text.addEventListener('input', () => { action.text=text.value; changed(node); });
        const remove=el('button','link-button remove','Remove action'); remove.type='button'; remove.addEventListener('click', () => { node.actions.splice(i,1); changed(node); renderActions(); }); card.append(label,text,remove); actionList.append(card);
      });
    }
    const add=el('button','link-button','+ Add action'); add.type='button'; add.addEventListener('click', () => { if (!node.actions) node.actions=[]; node.actions.push({verb:'',text:'',outcome:''}); changed(node); renderActions(); });
    actions.append(add); content.append(actions); renderActions();
    editable(content, 'Open questions', 'One question per line. Remove a line when it is resolved.', (node.questions || []).join('\n'), value => { node.questions=value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean); changed(node); });
    editable(content, 'Dependencies', 'IDs of storyboard items this depends on, one per line.', (node.depends_on || []).join('\n'), value => { node.depends_on=value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean); changed(node); });
    document.querySelectorAll('.tree .active').forEach(item => item.classList.remove('active'));
    document.querySelectorAll('[data-node-label]').forEach(label => { if (label.dataset.nodeLabel === id) label.parentElement.classList.add('active'); });
  }
  function renderHeader() {
    document.title = data.title + ' - Storyboard'; $('story-title').textContent=data.title;
    const meta=$('project-meta');
    function refreshMeta() {
      meta.replaceChildren();
      if (data.writing_language) meta.append(el('span','tag','Writing: '+data.writing_language));
      if (Array.isArray(data.target_languages) && data.target_languages.length) meta.append(el('span','tag','Languages: '+data.target_languages.join(', ')));
      if (data.asset_mode && data.asset_mode !== 'undecided') meta.append(el('span','tag',data.asset_mode === 'generate' ? 'Art: generate here' : 'Art: handoff'));
      const summary = el('span','tag','Production'); summary.id = 'production-summary'; summary.hidden = true; meta.append(summary); updateDots();
    }
    refreshMeta();
    const box=el('details','project-settings');
    box.open = !data.writing_language || !Array.isArray(data.target_languages) || !data.target_languages.length || !data.asset_mode || data.asset_mode === 'undecided';
    box.append(el('summary','','Project settings and open questions'));
    box.append(el('p','muted','Fill in what you know. These are preferences for discussion; changes do not approve the storyboard or start production.'));
    function addField(labelText, id, value, handler, multiline = false) {
      const label=el('label','muted',labelText); label.htmlFor=id;
      const input=el(multiline ? 'textarea' : 'input'); input.id=id; if (!multiline) input.type='text'; else input.rows=3; input.value=value;
      input.addEventListener('input', () => { handler(input.value); dirty=true; refreshMeta(); });
      box.append(label,input);
    }
    addField('Writing language', 'project-writing-language', data.writing_language || '', value => { data.writing_language=value.trim(); });
    addField('Target languages (one per line)', 'project-target-languages', (data.target_languages || []).join('\n'), value => { data.target_languages=value.split(/\r?\n/).map(item=>item.trim()).filter(Boolean); }, true);
    for (const [key, hint] of [['idea','what the sound is about, from the book'],['instruments','era and instruments'],['avoid','clichés and anachronisms to avoid'],['silence','where silence is the cue'],['motifs','themes that return (a frame story, a place)'],['format','file format and size budget']]) {
      addField('Sound direction: ' + key + ' (' + hint + ')', 'sound-direction-' + key, (data.sound_direction || {})[key] || '', value => { if (!data.sound_direction) data.sound_direction={}; if (value.trim()) data.sound_direction[key]=value; else delete data.sound_direction[key]; }, true);
    }
    const modeLabel=el('label','muted','Artwork production'); modeLabel.htmlFor='project-asset-mode';
    const mode=el('select'); mode.id='project-asset-mode';
    for (const [value,title] of [['undecided','Decide later'],['generate','Generate using available tools'],['handoff','Prepare prompts for another artist or agent']]) { const option=el('option','',title); option.value=value; mode.append(option); }
    mode.value=data.asset_mode || 'undecided';
    mode.addEventListener('change', () => { data.asset_mode=mode.value; dirty=true; refreshMeta(); announce('Artwork preference recorded; production still requires your approval.'); });
    box.append(modeLabel,mode);
    box.append(el('h3','','Style guide for artwork'), el('p','muted','Sent with every artwork prompt (tools/storyboard/art-handoff.py). Edit freely; changes take effect when the maker regenerates the handoff.'));
    if (!data.art_direction || typeof data.art_direction !== 'object') data.art_direction = {};
    for (const [key, title] of [['style','Style'],['palette','Palette'],['lighting','Lighting'],['camera','Camera and scale'],['figures','People and figures'],['avoid','Avoid'],['reference_images','Style reference images (project-relative paths, comma-separated)'],['native_sizes','Image tool output sizes (e.g. 1536x1024, 1024x1536)'],['reference_note','Instructions for working with the image tool']]) {
      addField(title, 'project-art-' + key, data.art_direction[key] || '', value => { if (value.trim()) data.art_direction[key] = value; else delete data.art_direction[key]; }, key !== 'native_sizes' && key !== 'reference_images');
    }
    addField('Project-wide open questions (one per line)', 'project-questions', (data.open_questions || []).join('\n'), value => { data.open_questions=value.split(/\r?\n/).map(item=>item.trim()).filter(Boolean); }, true);
    meta.after(box);
  }
  $('search').addEventListener('input', renderTree);
  $('export').addEventListener('click', () => {
    const bytes=JSON.stringify(data,null,2)+'\n'; const url=URL.createObjectURL(new Blob([bytes],{type:'application/json'}));
    const link=el('a'); link.href=url; link.download='storyboard-review.json'; document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    dirty=false; announce('Review downloaded. Share the JSON file with your game maker.');
  });
  $('import-file').addEventListener('change', event => {
    const file=event.target.files[0]; if (!file) return;
    if (dirty && !window.confirm('You have unsaved changes. Open another review anyway?')) { event.target.value=''; return; }
    if (file.size > 10000000) { alert('That review file is too large.'); event.target.value=''; return; }
    const reader=new FileReader(); reader.onload=() => { try {
      const incoming=validate(JSON.parse(reader.result));
      if (incoming.title !== data.title && !window.confirm('This review has a different title. Open it anyway?')) return;
      data=incoming; selectedId=null; dirty=false; $('detail').hidden=true; $('empty-detail').hidden=false;
      const old=document.querySelector('.project-settings'); if (old) old.remove(); renderHeader(); renderTree(); announce('Review opened.');
    } catch(error) { alert('Could not open review: '+error.message); } finally { event.target.value=''; } }; reader.readAsText(file);
  });
  window.addEventListener('beforeunload', event => { if (dirty) { event.preventDefault(); event.returnValue=''; } });
  try { data=validate(JSON.parse($('storyboard-data').textContent)); renderHeader(); renderTree(); }
  catch (error) { $('empty-detail').textContent='Unable to open storyboard: '+error.message; }
})();
