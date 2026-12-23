'use strict';
const $ = (id) => document.getElementById(id);
const node = (tag, cls='', value='') => {const e=document.createElement(tag); if(cls)e.className=cls; if(value!==undefined&&value!==null)e.textContent=String(value); return e;};
const user = document.body.dataset.user;
const staff = document.body.dataset.staff==='true';
const fmt = (v) => new Intl.NumberFormat('en-IN').format(v ?? 0);
const csrf = () => decodeURIComponent(document.cookie.split('; ').find(x=>x.startsWith('csrftoken='))?.split('=').slice(1).join('=')||'');
function errorText(value){
  if(typeof value==='string')return value;
  if(Array.isArray(value))return value.map(errorText).join('; ');
  return Object.entries(value||{}).map(([k,v])=>k.replaceAll('_',' ')+': '+errorText(v)).join('\n');
}
async function api(path,options={}){
  const res=await fetch('/api/v1/'+path,{...options,credentials:'same-origin',headers:{'Accept':'application/json',...(options.body?{'Content-Type':'application/json','X-CSRFToken':csrf()}:{}),...options.headers}});
  let value; try{value=await res.json();}catch{throw new Error('Unexpected server response. Please refresh.');}
  if(!res.ok)throw new Error(res.status===401?'Your session has expired. Please sign in again.':errorText(value));
  return value;
}
function pill(status){return node('span','status-pill '+String(status).toLowerCase().replaceAll(' ','-'),status);}
function dateLabel(d){if(!d)return '—';const dt=new Date(d+'T00:00:00');return Number.isNaN(dt.getTime())?d:dt.toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'});}
function cell(row,value,cls=''){const td=node('td',cls);if(value instanceof Node)td.append(value);else td.textContent=value??'—';row.append(td);return td;}
function emptyRow(body,col,text='No records found.'){const tr=node('tr'),td=node('td','empty',text);td.colSpan=col;tr.append(td);body.replaceChildren(tr);}
const statusKeys=[['total','Total','▤'],['open','Open','◷'],['closed','Closed','✓'],['rejected','Rejected','×']];
function metrics(target,data){
  target.replaceChildren(...statusKeys.map(([key,label,icon])=>{const card=node('div','metric '+key);const header=node('div','metric-header');header.append(node('span','',label),node('span','metric-icon',icon));card.append(header,node('strong','metric-value',data?fmt(data[key]):'—'));return card;}));
}
function reportTable(target,rows,firstLabel){
  const table=node('table','data-table'),head=node('thead'),header=node('tr'),body=node('tbody');
  [firstLabel,'Closed','Open','Rejected','Total'].forEach(h=>header.append(node('th','',h)));head.append(header);
  for(const r of rows){const tr=node('tr');cell(tr,r.label);['closed','open','rejected','total'].forEach(k=>cell(tr,fmt(r[k])));body.append(tr);}
  if(!rows.length)emptyRow(body,5,'No trackers in this period.');
  table.append(head,body);target.replaceChildren(table);
}
function monthChart(rows){
  const target=$('month-chart');target.replaceChildren();
  if(!rows.length){target.append(node('p','empty','No monthly activity in this period.'));return;}
  const max=Math.max(1,...rows.map(r=>r.total));
  rows.forEach(r=>{const row=node('div','bar-row'),bar=node('div','bar-track');bar.title=r.label+': '+r.closed+' closed, '+r.open+' open, '+r.rejected+' rejected';for(const k of ['closed','open','rejected']){const seg=node('span','bar-seg '+k);seg.style.width=(100*r[k]/max)+'%';bar.append(seg);}row.append(node('span','',r.label),bar,node('span','bar-value',fmt(r.total)));target.append(row);});
}
function selectedParams(){const p=new URLSearchParams();for(const k of ['year','month'])if($(k).value)p.set(k,$(k).value);return p;}
function setYears(years,selected){const select=$('year');select.replaceChildren(new Option('All years',''),...years.map(y=>new Option(y,y)));select.value=selected||'';}
function setupReport(page){
  let request=0;
  metrics($('totals'),null);metrics($(page==='home'?'fy':'today'),null);
  async function load(){const seq=++request;$('report-error').textContent='';
    try{
      const p=selectedParams();const data=await api('reports/'+page+'/?'+p);if(seq!==request)return;
      setYears(data.year_options,p.get('year'));metrics($('totals'),data.totals);
      if(page==='home'){
        metrics($('fy'),data.current_fy);const end=new Date(data.fy_end_exclusive+'T12:00:00');end.setDate(end.getDate()-1);const endDate=end.toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric'});
        $('fy-range').textContent=dateLabel(data.fy_start)+' – '+endDate+' · independent of selected period';
        $('fy-label').textContent='FY '+data.fy_start.slice(0,4)+(data.fy_start.slice(0,4)!==String(end.getFullYear())?'–'+String(end.getFullYear()).slice(-2):'');
      }else{
        metrics($('today'),data.today);$('today-label').textContent=dateLabel(data.today_date)+' · Created today, independent of selected period';
        $('period-label').textContent=($('month').value?$('month').selectedOptions[0].text+' · ':'')+($('year').value||'All years')+' · By created date';
        monthChart(data.monthly);reportTable($('monthly'),data.monthly,'Month');reportTable($('yearly'),data.yearly,'Year');reportTable($('departments'),data.departments,'Department');reportTable($('developers'),data.developers,'Developer');
      }
    }catch(e){if(seq===request)$('report-error').textContent=e.message;}
  }
  $('period-form').addEventListener('change',load);$('period-form').addEventListener('submit',e=>e.preventDefault());$('reset-period').addEventListener('click',()=>{$('year').value='';$('month').value='';load();});load();
  if(page==='home'){
    const body=$('my-recent');emptyRow(body,5,'Loading trackers…');
    api('trackers/?mine=1').then(data=>{body.replaceChildren();for(const r of data.results.slice(0,10)){const tr=node('tr'),link=node('a','strong',r.tracker_no);link.href='/trackers/?mine=1&id='+r.id;cell(tr,link);cell(tr,r.subject);cell(tr,r.department);cell(tr,pill(r.status));cell(tr,dateLabel(r.created_date));body.append(tr);}if(!data.results.length)emptyRow(body,5,'No trackers assigned to you yet.');}).catch(e=>emptyRow(body,5,e.message));
  }
}
function setupTrackers(){
  let page=1,seq=0,delay,recordId=null,developers=[],drawerSeq=0,saving=false;
  let listLoading=true,metadataLoading=true,metadataReady=false,editing=false,bulkSaving=false,rows=[],listing=null;
  const pending=new Map(), params=new URLSearchParams(location.search);
  const body=$('tracker-rows'),dialog=$('tracker-drawer');
  const filterIds=['search','status-filter','developer-filter','department-filter','mine-filter','clear-filters'];
  const fields=[
    ['tracker_no','Tracker No.','text',true],['department','Department','text',true],
    ['subject','Subject','textarea',true,true],['description','Description','textarea',false,true],
    ['type_of_request','Type of request','text',true],['developer','Developer','developer',true],
    ['status','Status','status',true],['external_status','External Status','textarea'],['expected_prod_deployment_date','Expected prod. deployment date','date'],
    ['prod_deployment_date','Prod. deployment date','date'],['business_approval_date','Business approval date','date'],
    ['release_pull_request','Release pull request','text',false,true],['created_date','Created date','date',true],
    ['owner','Owner','text',true],['approver_name','Approver name','text'],['estimated_hrs','Estimated Hrs','number']
  ];
  const editableRecord=r=>staff||r.developer===user;
  $('mine-filter').checked=params.get('mine')==='1';$('search').value=params.get('q')||'';
  $('status-filter').value=params.get('status')||'';
  function feedback(text){
    $('inline-feedback').textContent=text;
    $('inline-feedback').hidden=!text;
  }
  function updateControls(){
    $('inline-editor').hidden=!editing;
    $('edit-list').hidden=editing;
    $('edit-list').disabled=listLoading||metadataLoading||!metadataReady||!rows.some(editableRecord);
    $('new-tracker').disabled=editing;
    for(const id of filterIds)$(id).disabled=editing;
    $('developer-filter').disabled=editing||metadataLoading;
    $('department-filter').disabled=editing||metadataLoading;
    $('prev-page').disabled=editing||listLoading||!listing?.previous;
    $('next-page').disabled=editing||listLoading||!listing?.next;
    $('save-inline').disabled=bulkSaving||!pending.size;
    $('cancel-inline').disabled=bulkSaving;
    const count=pending.size,changes=[...pending.values()].reduce((n,r)=>n+Object.keys(r).length,0);
    $('edit-count').textContent=count?count+' tracker'+(count===1?'':'s')+' · '+changes+' changed field'+(changes===1?'':'s'):'No unsaved changes';
  }
  function setFilterOptions(id,label,options,selected){
    const select=$(id);
    select.replaceChildren(new Option(label,''),...options.map(([name,value])=>new Option(name,value)));
    if(selected&&!options.some(([,value])=>value===selected))select.append(new Option(selected,selected));
    select.value=selected||'';
  }
  async function loadFilters(initial=false){
    metadataLoading=true;updateControls();
    const devSelected=initial?params.get('developer'):$('developer-filter').value;
    const deptSelected=initial?params.get('department'):$('department-filter').value;
    try{
      const [list,filters]=await Promise.all([api('developers/'),api('trackers/filters/')]);
      developers=list;
      setFilterOptions('developer-filter','All developers',list.map(d=>[d.name+(d.name!==d.username?' ('+d.username+')':''),d.username]),devSelected);
      setFilterOptions('department-filter','All departments',filters.departments.map(d=>[d,d]),deptSelected);
      metadataReady=true;
    }catch(e){
      metadataReady=false;
      $('list-error').textContent='Could not load filter options: '+e.message;
    }finally{metadataLoading=false;updateControls();}
  }
  function makeInput(field,record,enabled,inline=false){
    const [key,label,type,required]=field;
    let input;
    if(type==='developer'||type==='status'){
      input=node('select');
      if(type==='developer'){
        developers.filter(d=>d.active||d.username===record?.developer).forEach(d=>input.append(new Option(d.name+(d.name!==d.username?' ('+d.username+')':''),d.username)));
      }else Array.from($('status-filter').options).filter(o=>o.value).forEach(o=>input.append(new Option(o.text,o.value)));
    }else if(type==='textarea'){
      input=node('textarea');input.rows=inline?2:key==='description'?6:2;if(key==='subject')input.maxLength=500;
    }else{
      input=node('input');input.type=type;
      if(type==='text')input.maxLength=({tracker_no:80,department:120,type_of_request:120,owner:150,approver_name:150,release_pull_request:500})[key]||500;
      if(type==='number'){input.min='0';input.max='9999999.99';input.step='0.01';}
    }
    const defaults={status:'Open',developer:user,owner:user,created_date:document.body.dataset.today};
    input.name=key;input.required=!!required;input.value=record?(record[key]??''):(defaults[key]||'');input.disabled=!enabled;
    return input;
  }
  function readValue(input,type){return (type==='date'||type==='number')?(input.value||null):input.value;}
  function equalValue(a,b,type){
    if(type==='number')return a==null||a===''?b==null||b==='':b!=null&&b!==''&&Number(a)===Number(b);
    return (a??'')===(b??'');
  }
  function showValue(r,key,type){
    if(key==='status')return pill(r.status);
    if(key==='developer')return r.developer_name;
    if(type==='date')return dateLabel(r[key]);
    if(key==='description'||key==='external_status'){const d=r[key]||'';return d.length>120?d.slice(0,117)+'…':d||'—';}
    return r[key]===null||r[key]===undefined||r[key]===''?'—':r[key];
  }
  function renderRows(){
    body.replaceChildren();body.classList.toggle('editing-rows',editing);
    for(const r of rows){
      const tr=node('tr');
      if(!editing){
        tr.tabIndex=0;tr.setAttribute('aria-label','View tracker '+r.tracker_no);
        tr.addEventListener('click',()=>openRecord(r.id));
        tr.addEventListener('keydown',e=>{if(e.target===tr&&(e.key==='Enter'||e.key===' ')){e.preventDefault();openRecord(r.id);}});
      }
      for(const field of fields){
        const [key,label,type]=field;
        if(key==='tracker_no'){
          if(editing){cell(tr,r.tracker_no,'strong');continue;}
          const button=node('button','text-button strong',r.tracker_no);button.type='button';
          button.addEventListener('click',e=>{e.stopPropagation();openRecord(r.id);});cell(tr,button);continue;
        }
        if(!editing||!editableRecord(r)||(key==='developer'&&!staff)){
          cell(tr,showValue(r,key,type),(key==='description'||key==='external_status')?'description-preview':'');continue;
        }
        const input=makeInput(field,r,true,true);
        input.classList.add('inline-input');input.setAttribute('aria-label',label+' for '+r.tracker_no);
        const delta=pending.get(r.tracker_no);
        if(delta&&Object.hasOwn(delta,key)){input.value=delta[key]??'';input.classList.add('changed');}
        input.addEventListener('input',()=>{
          const value=readValue(input,type),changes=pending.get(r.tracker_no)||{};
          if(equalValue(value,r[key],type)){delete changes[key];input.classList.remove('changed');}
          else{changes[key]=value;input.classList.add('changed');}
          if(Object.keys(changes).length)pending.set(r.tracker_no,changes);else pending.delete(r.tracker_no);
          tr.classList.toggle('modified-row',pending.has(r.tracker_no));updateControls();
        });
        cell(tr,input,'inline-cell');
      }
      tr.classList.toggle('modified-row',pending.has(r.tracker_no));body.append(tr);
    }
    if(!rows.length)emptyRow(body,fields.length,'No trackers match your search.');
  }
  async function load(){
    if(editing)return;
    const id=++seq,p=new URLSearchParams({page:String(page)});const q=$('search').value.trim();
    if(q)p.set('q',q);if($('mine-filter').checked)p.set('mine','1');
    for(const key of ['status','developer','department'])if($(key+'-filter').value)p.set(key,$(key+'-filter').value);
    listLoading=true;listing=null;rows=[];updateControls();emptyRow(body,fields.length,'Loading trackers…');
    $('list-error').textContent='';
    try{
      const data=await api('trackers/?'+p);if(id!==seq)return;
      rows=data.results;listing=data;renderRows();
      $('record-range').textContent=data.count?'Showing '+fmt((page-1)*100+1)+'–'+fmt((page-1)*100+rows.length)+' of '+fmt(data.count)+' records':'0 records';
      $('page-index').textContent=page+' / '+Math.max(1,Math.ceil(data.count/100));
    }catch(e){
      if(id===seq){$('list-error').textContent=e.message;emptyRow(body,fields.length,'Could not load trackers.');}
    }finally{if(id===seq){listLoading=false;updateControls();}}
  }
  $('search').addEventListener('input',()=>{clearTimeout(delay);listLoading=true;updateControls();delay=setTimeout(()=>{page=1;load();},280);});
  for(const id of ['mine-filter','status-filter','developer-filter','department-filter'])$(id).addEventListener('change',()=>{clearTimeout(delay);feedback('');page=1;load();});
  $('clear-filters').addEventListener('click',()=>{clearTimeout(delay);$('search').value='';$('mine-filter').checked=false;for(const filter of ['status','developer','department'])$(filter+'-filter').value='';feedback('');page=1;load();});
  $('prev-page').addEventListener('click',()=>{if(page>1&&!editing){page--;load();}});
  $('next-page').addEventListener('click',()=>{if(!editing){page++;load();}});
  $('edit-list').addEventListener('click',()=>{
    if(listLoading||metadataLoading||!metadataReady||!rows.some(editableRecord))return;
    clearTimeout(delay);feedback('');$('list-error').textContent='';editing=true;pending.clear();renderRows();updateControls();
    body.querySelector('.inline-input')?.focus();
  });
  $('cancel-inline').addEventListener('click',()=>{
    if(bulkSaving)return;if(pending.size&&!confirm('Discard all unsaved changes?'))return;
    pending.clear();editing=false;$('list-error').textContent='';renderRows();updateControls();
  });
  window.addEventListener('beforeunload',e=>{if(pending.size){e.preventDefault();e.returnValue='';}});
  $('save-inline').addEventListener('click',async()=>{
    if(bulkSaving||!pending.size)return;
    for(const input of body.querySelectorAll('.inline-input.changed'))if(!input.reportValidity())return;
    const records=[...pending].map(([tracker_no,changes])=>({tracker_no,...changes}));
    bulkSaving=true;updateControls();$('list-error').textContent='';
    body.querySelectorAll('.inline-input').forEach(input=>input.disabled=true);
    try{
      const result=await api('trackers/inline-update/',{method:'POST',body:JSON.stringify({records})});
      pending.clear();editing=false;feedback('Saved '+result.updated+' tracker'+(result.updated===1?'':'s')+'.');
      listLoading=true;updateControls();page=1;await loadFilters();await load();
    }catch(e){
      $('list-error').textContent=e.message;
      body.querySelectorAll('.inline-input').forEach(input=>input.disabled=false);
    }finally{bulkSaving=false;updateControls();}
  });
  function setForm(record){
    recordId=record?.id??null;const editable=!record||editableRecord(record);
    $('drawer-title').textContent=record?record.tracker_no:'New tracker';
    $('drawer-subtitle').textContent=record?(editable?'Edit tracker information':'View-only · Assigned to '+record.developer_name):'Create a support request';
    $('save-tracker').hidden=!editable;$('drawer-error').textContent='';const container=$('tracker-fields');container.replaceChildren();
    for(const field of fields){
      const [key,label,type,required,wide]=field,box=node('div','field'+(wide?' full-field':''));
      const lab=node('label','',label+(required?' *':''));lab.htmlFor='field-'+key;
      const enabled=editable&&!(key==='tracker_no'&&!!record)&&!(key==='developer'&&!staff);
      const input=makeInput(field,record,enabled);input.id='field-'+key;box.append(lab,input);container.append(box);
    }
  }
  async function openRecord(id){
    if(editing)return;
    const version=++drawerSeq;recordId=null;$('drawer-title').textContent=id?'Loading tracker…':'New tracker';$('drawer-subtitle').textContent='';$('tracker-fields').replaceChildren();$('save-tracker').hidden=true;$('drawer-error').textContent='';if(!dialog.open)dialog.showModal();
    try{const [list,record]=await Promise.all([api('developers/'),id?api('trackers/'+id+'/'):Promise.resolve(null)]);if(version!==drawerSeq||!dialog.open)return;developers=list;setForm(record);}catch(e){if(version===drawerSeq)$('drawer-error').textContent=e.message;}
  }
  $('new-tracker').addEventListener('click',()=>openRecord(null));$('close-drawer').addEventListener('click',()=>dialog.close());dialog.addEventListener('close',()=>{drawerSeq++;});
  $('tracker-form').addEventListener('submit',async e=>{
    e.preventDefault();if(saving)return;const payload={};
    for(const [key,label,type] of fields){const input=$('field-'+key);if(!input||input.disabled&&recordId)continue;payload[key]=readValue(input,type);}
    saving=true;$('save-tracker').disabled=true;$('drawer-error').textContent='';
    try{await api('trackers/'+(recordId?recordId+'/':''),{method:recordId?'PATCH':'POST',body:JSON.stringify(payload)});dialog.close();page=1;listLoading=true;await loadFilters();await load();}catch(e){$('drawer-error').textContent=e.message;}finally{saving=false;$('save-tracker').disabled=false;}
  });
  updateControls();loadFilters(true).then(()=>load());
  if(params.get('id')&&/^\d+$/.test(params.get('id')))openRecord(Number(params.get('id')));
}
const currentPage=document.querySelector('[data-page]')?.dataset.page;
if(currentPage==='home'||currentPage==='dashboard')setupReport(currentPage);
else if(currentPage==='trackers')setupTrackers();
document.querySelector('.mobile-menu')?.addEventListener('click',()=>document.querySelector('.sidebar').classList.toggle('visible'));
