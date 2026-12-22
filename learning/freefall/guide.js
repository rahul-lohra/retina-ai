'use strict';
(() => {
  const $ = selector => document.querySelector(selector);
  const main = $('#content');
  const {notes, sources} = window.GUIDE_DATA;
  const symbols = {
    grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    route:'M4 5h3a5 5 0 0 1 5 5v4a5 5 0 0 0 5 5h4M18 16l3 3-3 3M12 12V9a4 4 0 0 1 4-4h5M18 2l3 3-3 3',
    loop:'M20 10a8 8 0 0 0-14-4L3 9M3 4v5h5M4 14a8 8 0 0 0 14 4l3-3M21 20v-5h-5',
    play:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM10 8l6 4-6 4Z',
    book:'M12 6C9 3 5 4 2 4v15c4-1 7-1 10 1 3-2 6-2 10-1V4c-3 0-7-1-10 2Zm0 0v14',
    notes:'M6 3h13a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H6V3ZM4 7h4m-4 5h4m-4 5h4m3-10h5m-5 4h4',
    command:'M3 5h18v14H3zM7 9l3 3-3 3m6 0h4',
    code:'M7 7l-5 5 5 5M17 7l5 5-5 5M14 4l-4 16',
    search:'M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0Zm-2 4.7 6 6',
    menu:'M3 6h18M3 12h18M3 18h18',close:'M6 6l12 12M6 18 18 6',
    right:'M9 6l6 6-6 6',down:'M6 9l6 6 6-6',left:'M15 6l-6 6 6 6',
    arrow:'M4 12h16m-7-7 7 7-7 7',back:'M20 12H4m7-7-7 7 7 7',out:'M5 19 19 5M7 5h12v12',
    moon:'M20 15a9 9 0 0 1-11-11 9 9 0 1 0 11 11Z',
    sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
    mac:'M3 4h18v13H3ZM1 20h22',brain:'M2 7l10-5 10 5-10 5L2 7Zm0 5 10 5 10-5M2 17l10 5 10-5',
    gpu:'M5 5h14v14H5ZM9 9h6v6H9ZM9 2v3m6-3v3m-6 14v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3',
    copy:'M8 8h13v13H8ZM15 5V3H3v12h2',
    map:'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4',
    policy:'M4 7h9m4 0h3M4 17h3m4 0h9M17 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM11 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
    file:'M6 3h8l5 5v13H6ZM14 3v6h5M9 13h7m-7 4h5'
  };
  const icon = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${symbols[name]}"/></svg>`;
  document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon));

  // Notes remain plain text until the few supported Markdown constructs are rendered.
  const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
  const inline = s => esc(s).replace(/`([^`\n]+)`/g,'<code>$1</code>').replace(/\*\*([^*\n]+)\*\*/g,'<b>$1</b>');
  function codeBlock(header,code) {
    const [language,kind]=header.trim().split(/\s+/);
    const languages={python:'Python',swift:'Swift',json:'JSON',text:'Text'};
    const kinds={source:'From source',pseudocode:'Pseudocode',example:'Example',replay:'Recorded reply',output:'Parser output',tree:'Project tree'};
    const label=[languages[language]||language||'Code',kinds[kind]].filter(Boolean).join(' · ');
    return `<figure class="lessonCode dark"><figcaption>${esc(label)}
      <button data-copy-code type="button">${icon('copy')} Copy</button></figcaption>
      <pre tabindex="0" aria-label="${esc(label)}"><code>${esc(code)}</code></pre></figure>`;
  }
  function paragraph(block) {
    const diagram=block.match(/^!\[([^\]\n]+)\]\(\.\.\/diagrams\/([a-z0-9-]+\.svg)\)$/);
    if(diagram) {
      const url='diagrams/'+diagram[2];
      return `<a class="lessonDiagram" href="${url}" target="_blank" rel="noopener">
        <img src="${url}" alt="${esc(diagram[1])}"><span>Full size ${icon('out')}</span></a>`;
    }
    if(block.startsWith('- '))return '<ul>'+block.split(/\n- /).map(s=>'<li>'+inline(s.replace(/^- /,''))+'</li>').join('')+'</ul>';
    return '<p>'+inline(block)+'</p>';
  }
  function prose(text) {
    // Preserve blank lines, indentation and literal Markdown inside fenced code.
    return text.split(/^```([^\n]*)\n([\s\S]*?)\n```[ \t]*$/gm).map((chunk,i,parts)=>{
      if(i%3===1)return codeBlock(chunk,parts[i+1]);
      if(i%3===2)return '';
      return chunk.trim().split(/\n\s*\n/).filter(Boolean).map(paragraph).join('');
    }).join('');
  }
  function parseNote([key,md]) {
    const [head,...parts]=md.split(/^## +/m);
    const [title,...lead]=head.trim().split('\n');
    return [key,{title:title.replace(/^# +/,''), lead:lead.join(' ').trim(), parts:parts.map(part=>{
      const [name,...body]=part.trim().split('\n');
      return {name,body:body.join('\n').trim()};
    })}];
  }
  const chapters=Object.fromEntries(Object.entries(notes).map(parseNote));
  const pages={
    overview:['Overview','grid','01-architecture'],
    architecture:['Architecture in code','book','06-architecture-in-code'],
    routing:['Request routing','route','02-routing'],
    loop:['Agent loop','loop','03-loop'],
    replay:['Firefox replay','play','04-firefox'],
    commands:['Command guide','command'],
    sources:['Source map','code'],
    policy:['Design proposal','policy','05-request-policy'],
    notebook:['Learning notes','notes']
  };
  const pageIds=Object.keys(pages);
  const num=n=>String(n).padStart(2,'0');
  const path=id=>`<a class="path" href="#sources/${id}" title="View ${sources[id].label}">${icon('code')}${sources[id].path.split('/').pop()}${icon('right')}</a>`;
  const next=(href,label)=>`<a class="textlink" href="#${href}">${esc(label)}${icon('arrow')}</a>`;
  const intro=(title,lead)=>`<h1>${esc(title)}</h1><p class="lead">${inline(lead)}</p>`;
  const heading=(title,link='')=>`<div class="sectionTitle"><h2>${esc(title)}</h2>${link}</div>`;
  function rows(parts,links=[],open=-1) {
    return `<div class="rows">${parts.map(({name,body},i)=>`<details ${i===open?'open':''}>
      <summary><span class="index">${num(i+1)}</span>${esc(name)}${icon('down')}</summary>
      <div class="prose reveal">${prose(body)}${links[i]?path(links[i]):''}</div>
    </details>`).join('')}</div>`;
  }
  $('#sections').innerHTML=pageIds.map((id,i)=>`${i===0?'<div class="group">Explore</div>':id==='commands'?'<div class="group">Reference</div>':''}
    <a class="navi" href="#${id}" data-page="${id}">${icon(pages[id][1])}${pages[id][0]}</a>`).join('');

  const components={
    mac:['Mac client','Swift · macOS','Captures the screen and acts','The Swift app receives your input, captures permitted frames and executes approved commands. It reports the result of each action to Python over a local WebSocket.','client'],
    brain:['Python brain','Local service','Controls the task','Python chooses the route, prepares each request and checks the commands that come back. It decides when to stop and when to ask Qwen for another step.','loop'],
    gpu:['Qwen3-VL','JarvisLabs GPU','Plans the next steps','Qwen3-VL-8B-Instruct receives the task and selected context through an SSH tunnel. It streams command lines back to Python. Only the Mac client can post input to your apps.','provider']
  };
  const arrow='<svg aria-hidden="true"><line x1="1" y1="6" x2="99%" y2="6"/><svg x="99%" overflow="visible"><path d="M-7 1L0 6 -7 11"/></svg></svg>';
  const wires=(send,receive)=>`<div class="wires"><span>${send}${arrow}</span><span>${arrow}${receive}</span></div>`;
  function overview(ch) {
    const unit=id=>`<button class="component ${id}" data-unit="${id}" aria-pressed="${id==='brain'}" aria-controls="unit-copy">
      <img src="${id}.svg" alt=""><span class="cap"><strong>${components[id][0]}</strong><small>${components[id][1]}</small></span>
    </button>`;
    return `${intro(ch.title,ch.lead)}
      <section class="panel system" aria-label="Interactive system map">
        <div class="plate">
          <div class="flowHead"><span class="pair">${icon('map')}System map</span><span class="hint">Select a component</span></div>
          <div class="map">${unit('mac')}${wires('Task + frames','Actions')}${unit('brain')}${wires('Context','Commands')}${unit('gpu')}</div>
        </div>
        <div class="component-copy" id="unit-copy" aria-live="polite"></div>
      </section>
      ${heading(ch.parts[0].name,next('architecture','Walk through the code'))}
      <div class="prose">${prose(ch.parts[0].body)}</div>
      ${rows(ch.parts.slice(1),['capture','provider','safety','ack','executor'])}`;
  }
  function unitSelect(id) {
    const [,,title,copy,src]=components[id];
    document.querySelectorAll('[data-unit]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.unit===id));
    $('#unit-copy').innerHTML=`<span class="badge ${id}">${icon(id)}</span><div><h3>${title}</h3><p>${copy}</p></div>${path(src)}`;
  }

  // One Markdown chapter drives both the walkthrough and the continuous reading view.
  const stepSources=[
    ['app','provider','loop'], ['client','capture','input'], ['routing','instant'],
    ['tunnel','prompt','payload','provider'], ['parse'], ['safety','dispatch'], ['executor','ack'],
    ['loop','overlap','decider','done','retry','limits'], ['app','routing','executor'], ['observe','parse','loop']
  ];
  function architecture(ch,param) {
    const steps=ch.parts;
    const index=Number(param)-1;
    const i=Number.isInteger(index)&&steps[index]?index:0;
    const step=steps[i];
    const last=i===steps.length-1;
    const forward=last?'replay':'architecture/'+(i+2);
    return `${intro(ch.title,ch.lead)}
      <nav class="lessonNav" aria-label="Architecture steps">
        <div class="pair">
          <label class="stepPicker">Step ${i+1} of ${steps.length} ${icon('down')}
            <select aria-label="Jump to architecture step" id="lesson-step">
              ${steps.map((s,n)=>`<option value="${n+1}" ${n===i?'selected':''}>${num(n+1)} · ${esc(s.name)}</option>`).join('')}
            </select>
          </label>
          ${i?`<a class="btn" href="#architecture/${i}" aria-label="Previous step">${icon('left')}</a>`:''}
          <a class="btn primary" href="#${forward}">${last?'Firefox replay':'Next step'} ${icon('right')}</a>
        </div>
        <div class="stepTrack">${steps.map((s,n)=>`<a href="#architecture/${n+1}" aria-label="${num(n+1)} · ${esc(s.name)}" title="${esc(s.name)}" ${n===i?'aria-current="step"':''}></a>`).join('')}</div>
      </nav>
      <article class="prose lessonBody"><h2>${esc(step.name)}</h2>${prose(step.body)}</article>
      <aside class="stepSources" aria-label="Related code"><h3>In the source</h3>
        ${(stepSources[i]||[]).map(k=>`<a class="btn" href="#sources/${k}">${icon('code')} ${esc(sources[k].label)}</a>`).join('')}
      </aside>
      <div class="pair lessonEnd">${next('notebook/'+pages.architecture[2],'Read all steps')}
        ${next(forward,last?'View Firefox replay':'Next · '+steps[i+1].name)}</div>`;
  }

  // These are explanations of observed routes and loop branches, never live instructions.
  const examples={
    routing:[
      ['Open Firefox','Local shortcut','No planner call','The matcher recognizes an app name and proposes an open command. Local safety checks still apply.','instant','open "Firefox"'],
      ['Open a private window in Firefox','Qwen planner','The goal includes another step','The request goes beyond launching an app. Qwen receives the goal and the screen, then chooses the commands. The replay shows one actual test.','routing'],
      ['Scroll down','Local shortcut','No planner call','The client can scroll at the current pointer location without asking a model what to do.','instant'],
      ['Type "hello world"','Local shortcut','Literal text','The quoted words are treated as the requested text. A target or safety check can still prevent insertion.','instant','type "hello world"'],
      ['Open Terminal and type echo hello','Qwen planner','A multi-step instruction','The model can propose an open and a type command. The app must find a valid typing target. Typing text and pressing Return are separate actions.','dispatch'],
      ['Summarize the current screen','Qwen planner','Interpret visual content','Freefall needs a model to interpret the visible information. Qwen can reply without sending any keyboard or mouse input.','provider']
    ],
    loop:[
      ['Action acknowledged, no done','Continue','Another turn can start','The input went through, but the goal may still be incomplete. Python can begin a new request while the early completion check runs. The local default score falls short of its threshold.','overlap'],
      ['Model returns done','Check result','Verify before stopping','The normal local score of 0.5 meets the regular 0.5 threshold. A missing target or an unchanged screen after certain actions can still prevent completion.','done'],
      ['Duplicate shortcut','Skip input','An action can be blocked after a request','Python withholds the repeated shortcut and gives Qwen feedback. Another planning request can follow even though no new keys were sent.','dispatch'],
      ['Model only asks a question','Wait for user','End the current run','A reply consisting of a question with say and no action can end the task as asked. The user supplies the next instruction.','loop'],
      ['Unreadable reply','Retry possible','One turn can include another call','Before any commands were dispatched, an unreadable reply or transient model failure may allow a limited retry of that turn. A turn count cannot guarantee a strict API call count.','retry'],
      ['Time or turn limit reached','Stop','Stop planning','The default limits are 10 turns in Drive, 6 in Background and 120 seconds per task. A task can stop much earlier.','limits']
    ]
  };
  function options(id,ch,choice) {
    const loop=id==='loop';
    const all=examples[id];
    const i=all[choice]?choice:0;
    const [,label,title,body,src,cmd]=all[i];
    return `${intro(ch.title,ch.lead)}
      ${heading(loop?'What happens next?':'Where does this go?',loop?next('policy','Proposed controls'):next('replay','Trace a model request'))}
      <section class="panel split">
        <div class="options" role="group" aria-label="Examples">${all.map(([text],n)=>`<button data-choice="${n}" aria-pressed="${n===i}"><span class="number">${num(n+1)}</span>${esc(text)}</button>`).join('')}</div>
        <div class="scenario" aria-live="polite"><span class="status ${label==='Qwen planner'?'gpu':loop?'brain':''}">${label}</span>
          <h3>${title}</h3><p>${body}</p>${cmd?`<code>${esc(cmd)}</code>`:''}${path(src)}
        </div>
      </section>
      <div class="caps">${loop?'<span>Drive <b>10 turns</b></span><span>Background <b>6 turns</b></span><span>Timeout <b>120 s</b></span>':'<span>Examples from the macOS matcher with Finder in front. No commands run here.</span>'}</div>
      ${heading(loop?'Inside the loop':'Routing rules')}
      ${rows(ch.parts,loop?['observe','overlap','decider','limits','loop']:['routing','instant','decider','provider'],0)}`;
  }

  const trace=[
    ['Task input','Open a private window in Firefox','Route to Qwen','The local matcher found no instant command for this goal. Python attached a simulated Finder screen and sent the first planning request.',0],
    ['Qwen reply 1','open "Firefox"\nwait 500\npress cmd+shift+p','Shortcut sent once','The test client acknowledged all three lines. Finder remained in front. The response contained no done line, so the controller requested another plan.',1],
    ['Qwen reply 2','press cmd+shift+p','Duplicate blocked','The dispatcher recognized the acknowledged shortcut. It skipped the input and asked Qwen to plan again with that feedback.',1],
    ['Qwen reply 3','done "Opened Firefox private window as requested."','Task ended','The local controller accepted the completion message. The simulated client received one shortcut. No real Firefox window was opened or visually verified in this test.',1]
  ];
  function replay(ch,i) {
    if (!trace[i]) i=0;
    const [from,lines,title,body,keys]=trace[i];
    return `${intro(ch.title,ch.lead)}
      <section class="panel">
        <div class="replayTitle"><h3>Open a private window in Firefox</h3><span class="status brain">Simulated Mac</span></div>
        <div class="tabrow timeline" role="group" aria-label="Replay steps">${trace.map((step,n)=>`<button data-trace="${n}" aria-pressed="${n===i}">${n?'Call '+n:'Input'}</button>`).join('')}</div>
        <div class="duo" aria-live="polite">
          <div class="dark"><h3>${from}</h3><pre>${esc(lines)}</pre></div>
          <div><h3>${title}</h3><p>${body}</p></div>
        </div>
        <div class="stepHead">
          <div class="counter"><span>Qwen calls <b>${i}</b></span><span>⌘⇧P sent <b>${keys}</b></span></div>
          <div class="pair">
            <button class="btn" data-trace="${i-1}" ${i===0?'disabled':''} aria-label="Previous step">${icon('left')}</button>
            <button class="btn primary" data-trace="${(i+1)%4}">${i===3?'Replay':'Next step'}${icon(i===3?'loop':'arrow')}</button>
          </div>
        </div>
      </section>
      <p class="compactText">Real Qwen replies from a Background test with simulated actions. This offline replay never contacts the GPU.</p>
      ${heading('Incident notes',next('loop','Explore the loop'))}
      ${rows(ch.parts,['ack','loop','dispatch','done'],0)}`;
  }

  const commands=[
    ['App','open "Firefox"','Launch or target an application. Background can keep the foreground window unchanged.'],
    ['App','open "https://example.com"','Ask the client to open an address.'],
    ['Keyboard','type "echo hello"','Insert literal text into the focused field. This line does not press Return.'],
    ['Keyboard','press cmd+shift+p','Press one key combination. Its effect depends on the receiving app.'],
    ['Keyboard','hold shift','Keep a modifier pressed for the following actions.'],
    ['Keyboard','release shift','Release a held modifier.'],
    ['Pointer','move 240 160','Move the pointer to the specified location.'],
    ['Pointer','click 420 260','Click at a position in the current image.'],
    ['Pointer','double 420 260','Double-click at the specified position.'],
    ['Pointer','drag 120 90 380 210','Drag from one point to another.'],
    ['Pointer','scroll 300 240 0 500','Scroll vertically around a point. The last two values specify horizontal and vertical distance.'],
    ['Element','press #2','Activate an item from the current accessibility table. IDs can change when a new table arrives.'],
    ['Element','type #3 "Ada"','Focus the identified field and insert the requested text.'],
    ['Control','wait 500','Wait for 500 milliseconds. A wait does not itself call the planner.'],
    ['Control','inspect 20 30 240 120','Request a closer view of an area for a later turn.'],
    ['Control','say "Which file?"','Tell the user something or ask a question.'],
    ['Control','note "Search complete"','Keep a note for later turns in this task.'],
    ['Control','done "Shortcut sent"','Propose completion. Freefall applies the completion checks.']
  ];
  const filters=['All',...new Set(commands.map(c=>c[0]))];
  function commandPage(group) {
    const active=filters.includes(group)?group:'All';
    return `${intro('Command guide','Freefall parses a small command language. Each line can be checked and dispatched while the rest of the reply is still streaming.')}
      <div class="tabrow" role="group" aria-label="Filter examples">${filters.map(k=>`<button data-group="${k}" aria-pressed="${k===active}">${k}</button>`).join('')}</div>
      <section class="panel commands">
        <table><thead><tr><th>Example line</th><th>Effect</th></tr></thead><tbody>
          ${commands.filter(c=>active==='All'||c[0]===active).map(([,line,effect])=>`<tr><td><code>${esc(line)}</code></td><td>${effect}</td></tr>`).join('')}
        </tbody></table>
      </section>
      <div class="pair caps">Examples only. Availability depends on the execution mode and client. ${path('parse')}</div>`;
  }
  const srcKeys=Object.keys(sources);
  function sourcePage(id) {
    id=srcKeys.includes(id)?id:'loop';
    const src=sources[id];
    const address=src.path+':'+src.line;
    return `${intro('Source map','Follow a task from Swift to Python and back. These excerpts come from the local checkout when the guide was last built.')}
      <div class="sourceWrap">
        <select class="chooser" aria-label="Choose a source excerpt">${srcKeys.map(k=>`<option value="${k}" ${id===k?'selected':''}>${esc(sources[k].label)}</option>`).join('')}</select>
        <nav class="sourceList" aria-label="Source excerpts">
        ${srcKeys.map(k=>`<a class="sourceLink" ${id===k?'aria-current="true"':''} href="#sources/${k}">${esc(sources[k].label)}<small>${esc(sources[k].path.split('/').pop())} · L${sources[k].line}</small></a>`).join('')}
        </nav>
        <article class="sourceView">
          <h2>${esc(src.label)}</h2>
          <div class="codeHead"><span class="mono">${esc(address)}</span></div>
          <pre class="dark" tabindex="0" aria-label="Source code"><code>${src.code.map((s,n)=>`<span>${src.line+n}</span>${esc(s)}`).join('\n')}</code></pre>
          <div class="pair">
            <button class="btn" data-copy="${esc(address)}">${icon('copy')} Copy location</button>
            ${location.protocol==='file:' || location.pathname.includes('/learning/freefall/') ?
              `<a class="btn" target="_blank" rel="noopener" href="../../${esc(src.path)}#L${src.line}">Source file ${icon('out')}</a>` : ''}
          </div>
          <p class="compactText" id="copy-status" role="status"></p>
        </article>
      </div>`;
  }
  function notebook() {
    return `${intro('Learning notes','Our shared reference lives in the notes folder. Each entry is an editable Markdown file.')}
      <div class="caps">${next('notebook/add','Add a lesson')}<span>learning/freefall/notes/</span></div>
      <div class="notesList">${Object.entries(chapters).map(([key,ch],i)=>`<a class="lessonlink" href="#notebook/${encodeURIComponent(key)}"><span class="number">${num(i+1)}</span><div><h3>${esc(ch.title)}</h3><p>${inline(ch.lead)}</p></div>${icon('right')}</a>`).join('')}</div>`;
  }
  function article(key) {
    const ch=chapters[key];
    return `${intro(ch.title,ch.lead)}
      <div class="pair caps"><a class="btn" href="notes/${encodeURIComponent(key)}.md" target="_blank" rel="noopener">${icon('file')} Markdown ${icon('out')}</a>
      ${key==='05-request-policy'?'<span class="status mac">Proposed · Not installed</span>':next('notebook','All notes')}</div>
      ${key===pages.architecture[2]?next('architecture','Explore step by step'):''}
      <article class="prose">${ch.parts.map(p=>`<h2>${esc(p.name)}</h2>${prose(p.body)}`).join('')}</article>`;
  }
  function addLesson() {
    return `${intro('Add a lesson','Create a Markdown file for the shared notebook. Unsaved drafts disappear when you close or reload the page.')}
    <div class="prose">
      <p>Save the file in <code>learning/freefall/notes/</code>. Then run <code>Open Guide.command</code> in the guide folder to refresh the snapshot.</p>
      <div class="editor">
        <label>Lesson title<input id="lesson-title" type="text" maxlength="120" placeholder="What we learned"></label>
        <label>Summary<input id="lesson-summary" type="text" placeholder="One sentence for the index"></label>
        <label>Notes<textarea id="lesson-body" rows="8" placeholder="Observations, decisions and remaining questions"></textarea></label>
        <div class="pair"><button class="btn primary" id="save-note">Save Markdown</button>${next('notebook','All notes')}</div>
        <p role="status" id="save-status"></p>
      </div>
    </div>`;
  }
  // Saving is explicit. No browser database is needed to read the notebook.
  const draft={};
  const fields=['lesson-title','lesson-summary','lesson-body'];
  async function saveNote() {
    const [title,lead,body]=fields.map(id=>$('#'+id).value.trim());
    const message=$('#save-status');
    if (!title || !lead || !body) {
      message.textContent='Fill out all three fields to save a lesson.';
      return;
    }
    const slug=title.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,64)||'lesson';
    const name=`${new Date().toISOString().slice(0,10)}-${slug}.md`;
    const text=`# ${title}\n\n${lead}\n\n## Observations\n\n${body}\n`;
    try {
      if (window.showSaveFilePicker) {
        const file=await window.showSaveFilePicker({suggestedName:name,types:[{description:'Markdown',accept:{'text/markdown':['.md']}}]});
        const writer=await file.createWritable();
        await writer.write(text);
        await writer.close();
        message.textContent='File saved. If needed, move it into notes/ and run Open Guide.command.';
      } else {
        const link=document.createElement('a');
        link.href=URL.createObjectURL(new Blob([text],{type:'text/markdown'}));
        link.download=name;
        link.click();
        setTimeout(()=>URL.revokeObjectURL(link.href),30000);
        message.textContent='Download requested. Move the file into notes/ and run Open Guide.command.';
      }
    } catch (error) {
      message.textContent=error.name==='AbortError'?'Save cancelled. Your draft is still here.':'Save unavailable. Copy your text into a new .md file under notes/.';
    }
  }

  function render() {
    const [requested,encoded='']=location.hash.slice(1).split('/');
    const current=pageIds.includes(requested)?requested:'overview';
    let param='';
    try {param=decodeURIComponent(encoded);} catch {}
    const [label,,key]=pages[current];
    const chapter=chapters[key];
    const view={
      architecture:()=>architecture(chapter,param),
      overview:()=>overview(chapter), routing:()=>options(current,chapter,0), loop:()=>options(current,chapter,0),
      replay:()=>replay(chapter,0), commands:()=>commandPage(param), sources:()=>sourcePage(param),
      policy:()=>article(key), notebook:()=>param==='add'?addLesson():Object.hasOwn(chapters,param)?article(param):notebook()
    };
    const old=main.dataset.chapter;
    const retainScroll=old==='sources'&&current===old&&window.matchMedia('(min-width:701px)').matches;
    main.dataset.chapter=current;
    document.title=label+' · Freefall field guide';
    $('#crumb').textContent=label;
    document.querySelectorAll('[data-page]').forEach(a=>{
      if(a.dataset.page===current) a.setAttribute('aria-current','page');
      else a.removeAttribute('aria-current');
    });
    const index=pageIds.indexOf(current);
    const prev=pageIds[index-1], after=pageIds[index+1];
    main.innerHTML=view[current]()+`<nav aria-label="Adjacent chapters" class="footerNav">
      ${prev?`<a href="#${prev}">${icon('back')}${pages[prev][0]}</a>`:''}
      ${after?`<a href="#${after}">${pages[after][0]}${icon('arrow')}</a>`:next('overview','Back to overview')}
    </nav>`;
    if(current==='overview')unitSelect('brain');
    if($('#save-note'))fields.forEach(id=>{$('#'+id).value=draft[id]||'';});
    menu(false);
    if(!retainScroll){window.scrollTo(0,0);if(old)main.focus({preventScroll:true});}
  }

  // Update only the selected panel so open reference notes stay open.
  function swap(panel,markup,focus) {
    const holder=document.createElement('template');
    holder.innerHTML=markup;
    const updated=holder.content.querySelector(panel);
    main.querySelector(panel).replaceWith(updated);
    updated.querySelector(focus)?.focus({preventScroll:true});
  }
  main.addEventListener('input',event=>{
    if(fields.includes(event.target.id))draft[event.target.id]=event.target.value;
  });
  main.addEventListener('change',event=>{
    if(event.target.matches('.chooser'))location.hash='sources/'+event.target.value;
    if(event.target.id==='lesson-step')location.hash='architecture/'+event.target.value;
  });
  main.addEventListener('click',async event=>{
    const btn=event.target.closest('button');
    if(!btn)return;
    const id=main.dataset.chapter;
    const ch=chapters[pages[id][2]];
    const d=btn.dataset;
    if(d.unit)unitSelect(d.unit);
    if(d.choice)swap('.split',options(id,ch,+d.choice),'button[aria-pressed=true]');
    if(d.trace){
      const focus=btn.closest('.timeline')?'button[aria-pressed=true]':btn.matches('.primary')?'.primary':'.stepHead button:not(:disabled)';
      swap('.panel',replay(ch,+d.trace),focus);
    }
    if(d.group){
      main.querySelector('.commands').remove();
      const t=document.createElement('template');
      t.innerHTML=commandPage(d.group);
      main.querySelector('.tabrow').after(t.content.querySelector('.commands'));
      main.querySelectorAll('[data-group]').forEach(b=>b.setAttribute('aria-pressed',b===btn));
    }
    if(btn.id==='save-note')await saveNote();
    if(btn.hasAttribute('data-copy-code')){
      const code=btn.closest('figure').querySelector('code');
      try {await navigator.clipboard.writeText(code.textContent);btn.textContent='Copied';}
      catch {window.getSelection().selectAllChildren(code);btn.textContent='Selected';}
      setTimeout(()=>{btn.innerHTML=icon('copy')+' Copy';},1600);
    }
    if(d.copy){
      try {await navigator.clipboard.writeText(d.copy);$('#copy-status').textContent='Location copied.';}
      catch {$('#copy-status').textContent='Copy this location manually — '+d.copy;}
    }
  });

  const searchItems=[
    ...pageIds.map(id=>[pages[id][0],'Chapter',id,pages[id][1],id==='architecture'?'':notes[pages[id][2]]||'']),
    ...chapters[pages.architecture[2]].parts.map(({name,body},i)=>[name,'Step '+(i+1),'architecture/'+(i+1),'book',body]),
    ...Object.entries(chapters).map(([k,v])=>[v.title,'Note','notebook/'+encodeURIComponent(k),'file',notes[k]]),
    ...commands.map(([group,text,effect])=>[text,'Command','commands/'+group,'command',effect]),
    ...srcKeys.map(k=>[sources[k].label,'Code','sources/'+k,'code',sources[k].path+' '+sources[k].code.join(' ')]),
  ];
  const finder=$('#finder'),query=$('#query');
  function search(){
    const q=query.value.trim().toLowerCase();
    const words=q.split(/\s+/);
    const matches=searchItems.map(([title,type,url,symbol,text])=>{
      const target=(title+' '+text).toLowerCase();
      return {title,type,url,symbol,match:words.every(w=>target.includes(w)),rank:title.toLowerCase().includes(q)?0:1};
    }).filter(r=>r.match).sort((a,b)=>a.rank-b.rank);
    $('#results').innerHTML=matches.slice(0,q?30:pageIds.length).map(r=>`<a class="result" href="#${r.url}">${icon(r.symbol)}<strong>${esc(r.title)}</strong><small>${r.type}</small></a>`).join('')||'<p class="empty">No matches. Try “shortcut”, “done” or “loop.py”.</p>';
  }
  function openSearch(){menu(false);query.value='';search();finder.showModal();query.focus();}
  $('#search').onclick=openSearch;
  $('#cancel').onclick=()=>finder.close();
  query.oninput=search;
  finder.addEventListener('click',e=>{
    if(e.target.closest('a')||e.target===finder)finder.close();
  });
  finder.addEventListener('keydown',e=>{
    const list=Array.from(finder.querySelectorAll('a'));
    const i=list.indexOf(document.activeElement);
    if(e.key==='Enter'&&e.target===query)list[0]?.click();
    if(['ArrowDown','ArrowUp'].includes(e.key)){
      e.preventDefault();
      const n=e.key==='ArrowDown'?Math.min(i+1,list.length-1):i-1;
      (list[n]||query).focus();
    }
  });
  function menu(show){
    document.body.classList.toggle('open',show);
    $('#menu').setAttribute('aria-expanded',show);
    $('#shade').hidden=!show;
    $('.body').inert=show;
    if(show)$('#dismiss').focus();
  }
  $('#sections').onclick=e=>{if(e.target.closest('a'))menu(false);};
  $('.skip').onclick=e=>{e.preventDefault();main.focus();};
  $('.brand a').onclick=()=>menu(false);
  $('#menu').onclick=()=>menu(true);
  $('#dismiss').onclick=$('#shade').onclick=()=>{menu(false);$('#menu').focus();};
  window.matchMedia('(min-width:901px)').addEventListener('change',()=>menu(false));
  document.addEventListener('keydown',e=>{
    if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();openSearch();}
    if(e.key==='Escape'&&document.body.classList.contains('open')){menu(false);$('#menu').focus();}
  });
  function theme(mode){
    document.documentElement.dataset.theme=mode;
    $('#theme').innerHTML=icon(mode==='dark'?'sun':'moon');
    $('#theme').setAttribute('aria-label',mode==='dark'?'Use light theme':'Use dark theme');
  }
  let initial='light';
  try{initial=localStorage.getItem('freefall-guide-theme')||initial;}catch{}
  theme(initial);
  $('#theme').onclick=()=>{
    const mode=document.documentElement.dataset.theme==='dark'?'light':'dark';
    theme(mode);
    try{localStorage.setItem('freefall-guide-theme',mode);}catch{}
  };
  window.addEventListener('hashchange',render);
  render();
})();
