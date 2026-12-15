import { useState } from "react";

type Device = { id:number; name:string; android:string; ram:string; cpu:number; status:"Kapalı"|"Çalışıyor" };
const initial:Device[]=[
 {id:1,name:"BYHKN-ANDROID-01",android:"Android 15",ram:"4 GB",cpu:4,status:"Çalışıyor"},
 {id:2,name:"BYHKN-ANDROID-02",android:"Android 14",ram:"3 GB",cpu:2,status:"Kapalı"},
 {id:3,name:"BYHKN-ANDROID-03",android:"Android 13",ram:"4 GB",cpu:4,status:"Kapalı"}
];
const nav=["Genel Bakış","Sanal Cihazlar","Canlı Ekranlar","APK & Test Merkezi","Müşteri & Raporlar","Sistem & Kapasite","İşlem Kayıtları","Hesap"];
export default function Demo(){
 const [page,setPage]=useState("Genel Bakış");
 const [devices,setDevices]=useState(initial);
 const [notice,setNotice]=useState("Bu ekran örnek verilerle çalışan deneme modudur. Gerçek Android cihazına bağlı değildir.");
 const [showForm,setShowForm]=useState(false);
 const [name,setName]=useState("BYHKN-ANDROID-04");
 const [version,setVersion]=useState("Android 15");
 const add=()=>{setDevices(v=>[...v,{id:Date.now(),name,android:version,ram:"4 GB",cpu:4,status:"Kapalı"}]);setShowForm(false);setNotice("Örnek cihaz listeye eklendi. Gerçek cihaz oluşturulmadı.");};
 const card=(label:string,value:string,sub:string)=><div style={{background:"#111c2d",border:"1px solid #26364d",borderRadius:14,padding:18,minWidth:0}}><div style={{color:"#9fb0c7",fontSize:13}}>{label}</div><div style={{fontSize:27,fontWeight:750,margin:"8px 0"}}>{value}</div><div style={{color:"#91a2b8",fontSize:12}}>{sub}</div></div>;
 return <div style={{minHeight:"100vh",background:"#080d18",color:"#edf4ff",fontFamily:"Inter,system-ui,Arial",display:"flex"}}>
 <aside style={{width:230,background:"#0d1625",borderRight:"1px solid #223149",padding:18,boxSizing:"border-box",flexShrink:0}}><div style={{fontWeight:850,fontSize:22,letterSpacing:1}}>⬡ BY-HKN</div><div style={{fontSize:10,color:"#8ea2bd",letterSpacing:2,marginBottom:28}}>VIRTUAL DEVICE LAB</div>{nav.map(n=><button key={n} onClick={()=>setPage(n)} style={{display:"block",width:"100%",textAlign:"left",padding:"12px 10px",margin:"4px 0",border:0,borderRadius:9,background:page===n?"#1c3552":"transparent",color:page===n?"#fff":"#aabbd0",fontSize:14}}>{n}</button>)}<div style={{marginTop:24,fontSize:12,color:"#e5b96b"}}>● DEMO MODU</div></aside>
 <main style={{padding:24,width:"100%",maxWidth:1200,boxSizing:"border-box",margin:"0 auto"}}>
 <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,flexWrap:"wrap"}}><div><div style={{fontSize:12,color:"#90a5c0"}}>BY-HKN / YÖNETİM PANELİ</div><h1 style={{fontSize:27,margin:"8px 0 18px"}}>{page}</h1></div><span style={{border:"1px solid #80622e",color:"#f3c879",borderRadius:20,padding:"7px 12px",fontSize:12}}>ÖRNEK VERİ • DEMO</span></div>
 <div style={{background:"#2a2418",border:"1px solid #6b512b",color:"#f2d39a",padding:13,borderRadius:10,fontSize:13,marginBottom:20}}>ⓘ {notice}</div>
 {page==="Genel Bakış"&&<><div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(145px,1fr))",gap:12}}>{card("Toplam profil",String(devices.length),"Örnek cihaz profili")}{card("Çalışan cihaz","1","Demo verisi")}{card("CPU kullanımı","18%","Örnek değer")}{card("RAM kullanımı","4.2 GB","Örnek değer")}</div><h2 style={{fontSize:18,marginTop:28}}>Son cihazlar</h2>{devices.slice(0,3).map(d=><div key={d.id} style={{padding:14,borderBottom:"1px solid #26364d",display:"flex",justifyContent:"space-between",gap:10,flexWrap:"wrap"}}><b>{d.name}</b><span style={{color:"#9fb0c7"}}>{d.android} · {d.status}</span></div>)}</>}
 {page==="Sanal Cihazlar"&&<><div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:10,flexWrap:"wrap",marginBottom:16}}><p style={{color:"#9fb0c7"}}>Örnek Android profilleri · {devices.length} cihaz</p><button onClick={()=>setShowForm(!showForm)} style={{background:"#397bd8",color:"white",border:0,borderRadius:9,padding:"11px 16px",fontWeight:700}}>＋ Android Ekle</button></div>{showForm&&<div style={{background:"#111c2d",padding:16,borderRadius:12,marginBottom:16,display:"grid",gap:10}}><label>Cihaz adı<input value={name} onChange={e=>setName(e.target.value)} style={{display:"block",width:"100%",padding:10,marginTop:5,boxSizing:"border-box",background:"#080d18",color:"white",border:"1px solid #40516a",borderRadius:7}}/></label><label>Android sürümü<select value={version} onChange={e=>setVersion(e.target.value)} style={{display:"block",width:"100%",padding:10,marginTop:5,background:"#080d18",color:"white",border:"1px solid #40516a",borderRadius:7}}><option>Android 15</option><option>Android 14</option><option>Android 13</option><option>Android 12</option><option>Android 11</option></select></label><button onClick={add} style={{padding:12,border:0,borderRadius:8,background:"#23845b",color:"white",fontWeight:700}}>Örnek profili ekle</button></div>}{devices.map(d=><div key={d.id} style={{background:"#111c2d",border:"1px solid #26364d",borderRadius:12,padding:15,marginBottom:10,display:"flex",justifyContent:"space-between",gap:10,flexWrap:"wrap"}}><div><b>{d.name}</b><div style={{color:"#9fb0c7",fontSize:13,marginTop:6}}>{d.android} · {d.ram} RAM · {d.cpu} CPU</div></div><span style={{color:d.status==="Çalışıyor"?"#6fe0a4":"#aabbd0"}}>● {d.status}</span></div>)}</>}
 {page!=="Genel Bakış"&&page!=="Sanal Cihazlar"&&<div style={{background:"#111c2d",border:"1px solid #26364d",borderRadius:14,padding:22}}><h2 style={{marginTop:0}}>{page}</h2><p style={{color:"#aabbd0",lineHeight:1.7}}>Bu bölümün arayüz önizlemesi demo sürümünde gösteriliyor. Canlı veri ve gerçek cihaz işlemleri için By-Hkn sunucu bağlantısı gereklidir.</p></div>}
 <footer style={{marginTop:35,color:"#71839b",fontSize:12}}>BY-HKN · Telefon önizlemesi · Salt demo modu</footer>
 </main></div>;
}
