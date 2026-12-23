(function(){
  var KEY='__STORAGE_KEY__';
  var DURATION=__DURATION__;
  function def(){ return {started:false,submitted:false,elapsed:0,answers:{},self:{},attempts:[],auto:false}; }
  function load(){ try{ var s=JSON.parse(localStorage.getItem(KEY)||'null'); if(!s||typeof s!=='object') return def(); if(!s.answers) s.answers={}; if(!s.self) s.self={}; if(!s.attempts) s.attempts=[]; return s; }catch(e){ return def(); } }
  var state=load();
  function save(){ try{ localStorage.setItem(KEY, JSON.stringify(state)); }catch(e){} }
  var startedAt=Date.now();
  function nowSec(){ return Math.floor((Date.now()-startedAt)/1000); }
  function fmt(sec){ sec=Math.max(0,Math.round(sec)); var m=Math.floor(sec/60), r=sec%60; return (m<10?'0':'')+m+':'+(r<10?'0':'')+r; }
  function $(id){ return document.getElementById(id); }
  var clock=$('etclock'), lbl=$('etlbl'), hintEl=$('ethint'), progEl=$('etprog');
  var btnStart=$('btnStart'), btnSubmit=$('btnSubmit'), btnRetry=$('btnRetry'), resBox=$('examres');
  var items=[].slice.call(document.querySelectorAll('.examitem')).map(function(art){
    return { el:art, id:art.getAttribute('data-qid'), type:art.getAttribute('data-qtype'), ans:art.getAttribute('data-ans'), pts:parseInt(art.getAttribute('data-pts'),10)||0,
      opts:[].slice.call(art.querySelectorAll('.opt')), fb:art.querySelector('.fb'), det:art.querySelector('.ansd'), ta:art.querySelector('.ta'),
      self:art.querySelector('.selfrest'), smsg:art.querySelector('.smsg'), sbs:[].slice.call(art.querySelectorAll('.sb')) };
  });
  var hintTimer=null;
  function hint(msg){ if(!hintEl) return; hintEl.textContent=msg; hintEl.classList.add('show'); if(hintTimer) clearTimeout(hintTimer); hintTimer=setTimeout(function(){ hintEl.classList.remove('show'); }, 4000); }
  function clearHint(){ if(hintEl){ hintEl.classList.remove('show'); hintEl.textContent=''; } }

  function liveElapsed(){ return state.started && !state.submitted ? Math.max(state.elapsed, nowSec()) : state.elapsed; }
  function updateClock(){
    if(!lbl || !clock) return;
    if(state.submitted){ lbl.textContent='用时'; clock.textContent=fmt(state.elapsed); clock.classList.remove('danger'); return; }
    if(!state.started){ lbl.textContent='限时'; clock.textContent=fmt(DURATION); clock.classList.remove('danger'); return; }
    var rem=Math.max(0, DURATION - nowSec());
    lbl.textContent='剩余'; clock.textContent=fmt(rem); clock.classList.toggle('danger', rem<=300);
  }
  function answeredCount(){
    var n=0; items.forEach(function(it){
      var a=state.answers[it.id];
      if(it.type==='选择'){ if(a) n++; } else { if(a && String(a).trim()) n++; }
    });
    return n;
  }
  function updateProgress(){ if(progEl) progEl.textContent='已答 '+answeredCount()+' / '+items.length+' 题'; }

  function computeScore(){
    var obj=0, objTot=0, subj=0, subjTot=0, selfRated=0, subjCount=0;
    items.forEach(function(it){
      if(it.type==='选择'){ objTot+=it.pts; if(state.submitted && state.answers[it.id]===it.ans) obj+=it.pts; }
      else { subjTot+=it.pts; subjCount++; if(state.submitted && state.self[it.id]==='ok'){ subj+=it.pts; selfRated++; } else if(state.submitted && state.self[it.id]==='no'){ selfRated++; } }
    });
    return {obj:obj,objTot:objTot,subj:subj,subjTot:subjTot,selfRated:selfRated,subjCount:subjCount,total:obj+subj};
  }
  function bestScore(){
    var b=0; state.attempts.forEach(function(a){ if(a.score>b) b=a.score; }); return b;
  }
  function syncAttempt(){
    var sc=computeScore(), t=Date.now();
    if(state.attempts.length){ var last=state.attempts[state.attempts.length-1]; last.score=sc.total; last.elapsed=state.elapsed; last.auto=!!state.auto; last.ts=t; }
    else state.attempts.push({score:sc.total, elapsed:state.elapsed, auto:!!state.auto, ts:t});
  }

  function renderResult(){
    if(!state.submitted){ resBox.style.display='none'; resBox.innerHTML=''; return; }
    var sc=computeScore(), best=bestScore();
    var html='<div class="er-head">'+(state.auto?'时间到，已自动交卷':'已交卷')+' · 用时 '+fmt(state.elapsed)+' · 共 '+state.attempts.length+' 次作答</div>';
    html+='<div class="er-big">'+sc.total+' <small>/ __TOTAL__ 分</small></div>';
    html+='<div class="er-line">选择题 <b>'+sc.obj+' / '+sc.objTot+'</b>　非选择题 <b>'+sc.subj+' / '+sc.subjTot+'</b>（已自评 '+sc.selfRated+' / '+sc.subjCount+' 题）</div>';
    if(sc.selfRated<sc.subjCount) html+='<div class="er-line">非选择题还没自评完：逐题点「算对了 / 算错了」，总分实时更新。</div>';
    html+='<div class="er-best">'+(best>sc.total?'最高分 '+best+' 分（这次不是最好）':'当前就是最高分 '+best+' 分')+'</div>';
    html+='<div class="er-tip">选择题的错选与未答已自动展开解析；非选择题自评「算错」也会展开。错题请回《错题复习资料》对应专题重看，再做一次就重开计时。</div>';
    resBox.innerHTML=html; resBox.style.display='block';
  }

  function refresh(openWrong){
    if(state.started && !state.submitted){ startedAt=Date.now()-state.elapsed*1000; }
    var active=state.started && !state.submitted;
    if(btnStart) btnStart.style.display = state.started ? 'none':'inline-block';
    if(btnSubmit) btnSubmit.style.display = active ? 'inline-block':'none';
    if(btnRetry) btnRetry.style.display = state.submitted ? 'inline-block':'none';
    updateClock(); updateProgress(); renderResult();

    items.forEach(function(it){
      var a=state.answers[it.id];
      it.el.className='examitem';
      if(it.type==='选择'){
        it.opts.forEach(function(btn){
          var k=btn.getAttribute('data-k');
          btn.className='opt'; btn.disabled=!active;
          if(active && a===k) btn.classList.add('picked');
          if(state.submitted){
            if(k===it.ans) btn.classList.add('correct');
            if(k===a && k!==it.ans) btn.classList.add('wrong');
          }
        });
        if(state.submitted){
          var ok=(a===it.ans);
          it.el.classList.add(ok?'done':'wrongy');
          it.fb.className='fb show '+(ok?'ok':(a?'no':'warn'));
          if(ok) it.fb.textContent='✓ 答对了，+'+it.pts+' 分';
          else if(a) it.fb.textContent='✗ 你选了 '+a+'，正确答案是 '+it.ans+'（0 分）';
          else it.fb.textContent='未作答，正确答案是 '+it.ans+'（0 分）';
          if(openWrong && !ok && it.det) it.det.open=true;
        } else { it.fb.className='fb'; it.fb.textContent=''; if(!active && it.det) it.det.open=false; }
      } else {
        if(it.ta){ it.ta.disabled=!active; it.ta.value=a||''; }
        if(it.self) it.self.classList.toggle('show', state.submitted);
        var v=state.self[it.id];
        it.sbs.forEach(function(b){ b.disabled=!state.submitted; b.classList.toggle('on', !!v && b.getAttribute('data-self')===v); });
        if(it.smsg){
          if(!state.submitted){ it.smsg.textContent=''; it.smsg.className='smsg'; }
          else if(v==='ok'){ it.smsg.textContent='已自评：算对了，计 '+it.pts+' 分'; it.smsg.className='smsg ok'; }
          else if(v==='no'){ it.smsg.textContent='已自评：算错了，计 0 分'; it.smsg.className='smsg no'; }
          else { it.smsg.textContent='待自评（不计分）'; it.smsg.className='smsg'; }
        }
        if(state.submitted){ if(v==='ok') it.el.classList.add('done'); else if(v==='no') it.el.classList.add('wrongy'); }
        if(openWrong && v==='no' && it.det) it.det.open=true;
      }
    });
  }

  function start(){
    if(state.started) return;
    state.started=true; state.submitted=false; state.elapsed=0; state.answers={}; state.self={}; state.auto=false;
    startedAt=Date.now(); save(); clearHint(); refresh(false);
  }
  function finish(auto){
    if(!state.started || state.submitted) return;
    state.elapsed = auto ? DURATION : Math.min(DURATION, Math.max(state.elapsed, nowSec()));
    state.submitted=true; state.auto=!!auto;
    syncAttempt(); save(); refresh(true);
    try{ window.scrollTo({top: document.getElementById('paper').getBoundingClientRect().top + window.scrollY - 80, behavior:'smooth'}); }catch(e){}
  }
  function submit(){
    if(!state.started || state.submitted) return false;
    var blank=0; items.forEach(function(it){ var a=state.answers[it.id]; if(!a || !String(a).trim()) blank++; });
    if(!window.confirm('确认交卷？'+ (blank? '还有 '+blank+' 题未作答。' : '已经全部作答。'))) return false;
    finish(false); return true;
  }
  function retry(){
    if(!window.confirm('清空这一遍的作答，重新计时？最高分记录会保留。')) return false;
    state.started=false; state.submitted=false; state.elapsed=0; state.answers={}; state.self={}; state.auto=false;
    save(); clearHint(); refresh(false);
    try{ window.scrollTo({top:0, behavior:'smooth'}); }catch(e){}
    return true;
  }
  function optionClick(ev){
    var btn=ev.currentTarget, art=btn.closest ? btn.closest('.examitem') : btn.parentNode.parentNode;
    var qid=art.getAttribute('data-qid');
    if(!state.started){ hint('请先点右上角「开始答题」，计时开始后再作答。'); return; }
    if(state.submitted) return;
    state.answers[qid]=btn.getAttribute('data-k'); save(); refresh(false);
  }
  function selfClick(ev){
    var btn=ev.currentTarget, art=btn.closest ? btn.closest('.examitem') : btn.parentNode.parentNode;
    var qid=art.getAttribute('data-qid');
    if(!state.submitted) return;
    state.self[qid]=btn.getAttribute('data-self');
    var sc=computeScore(); if(state.attempts.length) state.attempts[state.attempts.length-1].score=sc.total;
    save(); refresh(false);
    if(state.self[qid]==='no'){ var d=art.querySelector('.ansd'); if(d) d.open=true; }
  }

  if(btnStart) btnStart.addEventListener('click', start);
  if(btnSubmit) btnSubmit.addEventListener('click', submit);
  if(btnRetry) btnRetry.addEventListener('click', retry);
  items.forEach(function(it){
    it.opts.forEach(function(b){ b.addEventListener('click', optionClick); });
    it.sbs.forEach(function(b){ b.addEventListener('click', selfClick); });
    if(it.ta) it.ta.addEventListener('input', function(){
      if(!state.started || state.submitted) return;
      state.answers[it.id]=it.ta.value; save(); updateProgress();
    });
  });
  window.addEventListener('beforeunload', function(){
    if(state.started && !state.submitted){ state.elapsed=Math.min(DURATION, nowSec()); save(); }
  });
  setInterval(function(){
    if(state.started && !state.submitted){
      if(nowSec()>=DURATION){ finish(true); }
      else { state.elapsed=Math.min(DURATION, nowSec()); updateClock(); }
    }
  }, 500);

  if(state.started && !state.submitted) startedAt=Date.now()-state.elapsed*1000;
  refresh(false);
  // debug hook (read-only state access for self-checks)
  window.__exam={ getState:function(){return state;}, getScore:computeScore, start:start, submit:submit, finish:finish };
})();
