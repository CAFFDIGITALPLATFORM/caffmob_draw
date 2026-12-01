import json
import sys
from copy import deepcopy
from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import QColor, QBrush, QPen, QFont, QDoubleValidator, QAction
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QSplitter, QGraphicsView, QGraphicsScene, QGraphicsRectItem, QGraphicsLineItem,
    QGraphicsTextItem, QGraphicsProxyWidget, QLineEdit, QPushButton, QLabel,
    QTabWidget, QScrollArea, QComboBox, QCheckBox, QMessageBox, QPlainTextEdit,
    QDialog, QDialogButtonBox, QToolBar, QSizePolicy
)

THICKNESS_OPTIONS = (6, 15, 18, 25)

class Core:
    def __init__(self): self.reset()
    def reset(self):
        self.host={"providerName":"CAFF_MOB_Core","maxSheetLength":2750,"maxSheetWidth":1830,"bloquear_extrapolacao":False}
        self.width,self.height,self.depth=1000,2400,510; self.assembly="LATERAL_PASSANTE"
        self.structure={k:False for k in ("lateralEsq","lateralDir","baseInf","baseSup","fundo","contraFrente","travessaTraseira","rodape")}; self.structure["rodapeAltura"]=80
        self.thickness={k:15 for k in ("lateralEsq","lateralDir","baseInf","baseSup","divisoria","prateleira","fundo","gaveta")}
        self.back={"fixacao":"ENCAIXADO","recuo":10}; self.vertical_dividers=[]; self.shelves=[]; self.drawer_banks=[]; self.internos=[]
        self.hinged={"enabled":False,"count":2,"thickness":18,"isOpen":False}; self.sliding={"enabled":False,"basePosition":"DENTRO","trackDepth":70,"baseThickness":18,"leafCount":2,"overlap":30,"isOpen":False}
        self.next_id=1; self.selected=None; self.selected_bay=0; self.step=10
    def uid(self,p): v=f"{p}_{self.next_id}"; self.next_id+=1; return v
    def has_structure(self): return any(self.structure[k] for k in ("lateralEsq","lateralDir","baseInf","baseSup","fundo"))
    def inner(self):
        s,t=self.structure,self.thickness; left=t["lateralEsq"] if s["lateralEsq"] else 0; right=self.width-(t["lateralDir"] if s["lateralDir"] else 0); bottom=(self.structure["rodapeAltura"] if s["rodape"] else 0)+(t["baseInf"] if s["baseInf"] else 0); top=self.height-(t["baseSup"] if s["baseSup"] else 0)
        rec=self.sliding["trackDepth"] if self.sliding["enabled"] and self.sliding["basePosition"]=="DENTRO" else 0; back=t["fundo"]+(self.back["recuo"] if self.back["fixacao"]=="ENCAIXADO" else 0) if s["fundo"] else 0
        return {"left":left,"right":right,"width":max(0,right-left),"bottom":bottom,"top":top,"height":max(0,top-bottom),"usableDepth":max(80,self.depth-back-rec)}
    def bays(self):
        ib=self.inner(); out=[]; cur=0
        for i,d in enumerate(sorted(self.vertical_dividers,key=lambda x:x["x"])):
            end=max(cur,d["x"]-d["thickness"]/2); out.append({"index":i,"xStart":cur,"xEnd":end,"width":max(0,end-cur)}); cur=min(ib["width"],d["x"]+d["thickness"]/2)
        out.append({"index":len(out),"xStart":cur,"xEnd":ib["width"],"width":max(0,ib["width"]-cur)}); return out
    def add_divider(self):
        if not self.has_structure(): self.quick_build()
        b=self.bays()[self.selected_bay]; d={"id":self.uid("vdiv"),"x":round(((b["xStart"]+b["xEnd"])/2)/self.step)*self.step,"thickness":self.thickness["divisoria"],"recuoFrontal":0,"recuoTraseiro":0}; self.vertical_dividers.append(d); self.selected={"type":"vdiv","id":d["id"]}
    def add_shelf(self):
        if not self.has_structure(): self.quick_build()
        ib=self.inner(); vals=sorted(x["z"] for x in self.shelves if x["bayIndex"]==self.selected_bay); pts=[0]+vals+[ib["height"]]; gap,mid=max((pts[i+1]-pts[i],(pts[i+1]+pts[i])/2) for i in range(len(pts)-1)); sh={"id":self.uid("shelf"),"bayIndex":self.selected_bay,"z":round(mid/self.step)*self.step,"thickness":self.thickness["prateleira"],"recuoFrontal":0,"recuoTraseiro":0}; self.shelves.append(sh); self.selected={"type":"shelf","id":sh["id"]}
    def quick_build(self):
        for k in ("lateralEsq","lateralDir","baseInf","baseSup","fundo"): self.structure[k]=True
    def add_drawers(self):
        if not self.has_structure(): self.quick_build()
        bank={"id":self.uid("dbank"),"bayIndex":self.selected_bay,"zStart":0,"zEnd":760,"gap":3,"useSlideModel":True,"drawers":[{"id":self.uid("dr"),"model":"s_cf_reta","isOpen":False} for _ in range(4)]}; self.drawer_banks=[b for b in self.drawer_banks if b["bayIndex"]!=self.selected_bay]+[bank]; self.selected={"type":"drawerBank","id":bank["id"]}
    def delete_selected(self):
        if not self.selected: return False
        typ,ident=self.selected["type"],self.selected["id"]
        if typ=="vdiv": self.vertical_dividers[:]=[x for x in self.vertical_dividers if x["id"]!=ident]
        elif typ=="shelf": self.shelves[:]=[x for x in self.shelves if x["id"]!=ident]
        elif typ=="drawerBank": self.drawer_banks[:]=[x for x in self.drawer_banks if x["id"]!=ident]
        else: return False
        self.selected=None; return True
    def payload(self): return {"schema":"caff_mob_armario_v2","blender_target":"5.2.0","host_contract":self.host,"dimensions_mm":{"width":self.width,"height":self.height,"depth":self.depth},"assembly":self.assembly,"structure":self.structure,"thickness":self.thickness,"back_config":self.back,"vertical_dividers":self.vertical_dividers,"shelves":self.shelves,"drawer_banks":self.drawer_banks,"internos":self.internos,"hinged_doors":self.hinged,"sliding_doors":self.sliding}
    def cutlist(self):
        ib=self.inner(); p=[]; s=self.structure; t=self.thickness
        def add(n,w,h,th,note): p.append({"name":n,"w":round(w),"h":round(h),"th":th,"note":note,"exceeds":max(w,h)>max(self.host["maxSheetLength"],self.host["maxSheetWidth"])})
        if s["lateralEsq"]: add("Lateral Esquerda",self.depth,self.height,t["lateralEsq"],self.assembly)
        if s["lateralDir"]: add("Lateral Direita",self.depth,self.height,t["lateralDir"],self.assembly)
        if s["baseInf"]: add("Base Inferior",self.width,self.depth,t["baseInf"],self.assembly)
        if s["baseSup"]: add("Base Superior",self.width,self.depth,t["baseSup"],self.assembly)
        for i,d in enumerate(self.vertical_dividers): add(f"Divisória {i+1}",ib["usableDepth"],ib["height"],d["thickness"],"Interna")
        for i,sh in enumerate(self.shelves):
            b=self.bays()[sh["bayIndex"]]; add(f"Prateleira {i+1}",b["width"],ib["usableDepth"],sh["thickness"],"Interna")
        return p

class InlineLineEdit(QLineEdit):
    escapePressed=Signal()
    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Escape:
            self.escapePressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)

class InlineEditor:
    def __init__(self,view,pos,value,commit,owner):
        self.view=view; self.owner=owner; self.commit_fn=commit; self.closed=False
        self.edit=InlineLineEdit(str(round(value))); self.edit.setAlignment(Qt.AlignCenter); self.edit.setFixedWidth(92)
        self.edit.setValidator(QDoubleValidator(0,99999,1,self.edit)); self.edit.setStyleSheet("QLineEdit{background:#fff7cc;border:2px solid #2563eb;border-radius:5px;padding:4px;color:#111827;font-weight:700;}")
        self.proxy=view.scene().addWidget(self.edit); self.proxy.setZValue(10000); self.proxy.setPos(pos-QPointF(46,15)); self.edit.selectAll(); self.edit.setFocus()
        self.edit.editingFinished.connect(self.finish); self.edit.escapePressed.connect(self.cancel)
    def finish(self):
        if self.closed: return
        try: value=float(self.edit.text())
        except ValueError: self.edit.setFocus(); return
        self.close()
        self.commit_fn(value)
    def cancel(self): self.close()
    def close(self):
        if self.closed: return
        self.closed=True
        proxy=self.proxy; self.proxy=None
        if proxy:
            try: self.view.scene().removeItem(proxy)
            except RuntimeError: pass
        if getattr(self.owner,"inline",None) is self: self.owner.inline=None

class Canvas(QGraphicsView):
    clicked=Signal(object,object); measure=Signal(str,QPointF); changed=Signal()
    def __init__(self,kind,parent=None):
        super().__init__(parent); self.kind=kind; self.setScene(QGraphicsScene(self)); self.setRenderHint(self.renderHints()); self.setDragMode(QGraphicsView.RubberBandDrag); self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse); self.setResizeAnchor(QGraphicsView.AnchorViewCenter); self.setMouseTracking(True); self._pan=None
    def wheelEvent(self,e): self.scale(1.15 if e.angleDelta().y()>0 else 1/1.15,1.15 if e.angleDelta().y()>0 else 1/1.15)
    def mousePressEvent(self,e):
        if e.button()==Qt.MiddleButton: self._pan=e.position(); self.setCursor(Qt.ClosedHandCursor); return
        p=self.mapToScene(e.position().toPoint()); item=self.scene().itemAt(p,self.transform()); self.clicked.emit(item,p); super().mousePressEvent(e)
    def mouseMoveEvent(self,e):
        if self._pan is not None: d=e.position()-self._pan; self._pan=e.position(); self.horizontalScrollBar().setValue(self.horizontalScrollBar().value()-int(d.x())); self.verticalScrollBar().setValue(self.verticalScrollBar().value()-int(d.y())); return
        super().mouseMoveEvent(e)
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MiddleButton: self._pan=None; self.setCursor(Qt.ArrowCursor); return
        super().mouseReleaseEvent(e)
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Delete,Qt.Key_Backspace): self.parentWidget().window().delete_selected(); return
        super().keyPressEvent(e)

class Piece(QGraphicsRectItem):
    def __init__(self,rect,kind,ident,selected=False):
        super().__init__(rect); self.kind,self.ident=kind,ident; self.setData(0,kind); self.setData(1,ident); self.setBrush(QBrush(QColor("#2563eb" if selected else "#c9a77c"))); self.setPen(QPen(QColor("#1d4ed8" if selected else "#6b4f32"),2)); self.setFlag(QGraphicsRectItem.ItemIsSelectable,True)

class Editor(QMainWindow):
    def __init__(self):
        super().__init__(); self.core=Core(); self.inline=None; self.setWindowTitle("Construtor de Armários CAFF MOB — Editor Paramétrico"); self.resize(1500,900); self.setMinimumSize(1050,680); self.setStyleSheet("QMainWindow,QWidget{background:#eef1f5;color:#1f2937;} QToolBar{background:#fff;border-bottom:1px solid #cbd5e1;} QPushButton{padding:6px 9px;border:1px solid #cbd5e1;border-radius:4px;background:#fff;} QPushButton:hover{background:#dbeafe;} QTabBar::tab{padding:8px 10px;} QGroupBox{font-weight:bold;}"); self.build_ui(); self.render()
    def build_ui(self):
        tb=QToolBar(); self.addToolBar(tb)
        for text,fn in (("Montar Caixa",self.quick_build),("Limpar",self.reset),("Frontal",lambda:self.front.fitInView(self.front.scene().itemsBoundingRect(),Qt.KeepAspectRatio)),("Corte Lateral",lambda:self.side.fitInView(self.side.scene().itemsBoundingRect(),Qt.KeepAspectRatio)),("Cotas",self.render),("Exportar JSON",self.show_json)):
            a=QAction(text,self); a.triggered.connect(fn); tb.addAction(a)
        root=QSplitter(Qt.Horizontal); self.setCentralWidget(root); views=QSplitter(Qt.Horizontal); self.front=Canvas("front",self); self.side=Canvas("side",self); views.addWidget(self.front); views.addWidget(self.side); views.setSizes([700,420]); root.addWidget(views); root.addWidget(self.make_panel()); root.setSizes([1120,380]); self.front.clicked.connect(self.item_clicked); self.side.clicked.connect(self.item_clicked)
    def make_panel(self):
        box=QWidget(); lay=QVBoxLayout(box); self.tabs=QTabWidget(); names=[("Estrutura",self.tab_structure),("Divisões",self.tab_divisions),("Gavetas",self.tab_drawers),("Internos",self.tab_internals),("Portas",self.tab_doors),("Deslizantes",self.tab_sliding),("Fundos",self.tab_back)]
        for name,fn in names:
            w=QWidget(); l=QVBoxLayout(w); fn(l); l.addStretch(); self.tabs.addTab(w,name)
        self.tabs.currentChanged.connect(lambda _:self.statusBar().showMessage("Aba carregada: "+self.tabs.tabText(self.tabs.currentIndex())))
        lay.addWidget(self.tabs); self.sel_label=QLabel("Seleção: Nenhuma"); lay.addWidget(self.sel_label); btn=QPushButton("Excluir peça selecionada (Delete)"); btn.clicked.connect(self.delete_selected); lay.addWidget(btn); return box
    def row(self,l,label,value,fn):
        w=QWidget(); f=QHBoxLayout(w); f.setContentsMargins(0,2,0,2); f.addWidget(QLabel(label)); e=QLineEdit(str(value)); e.setMaximumWidth(100); e.returnPressed.connect(lambda:fn(e.text())); f.addStretch(); f.addWidget(e); l.addWidget(w); return e
    def button(self,l,text,fn): b=QPushButton(text); b.clicked.connect(fn); l.addWidget(b); return b
    def tab_structure(self,l):
        l.addWidget(QLabel("Dimensões gerais (mm)")); self.row(l,"Largura",self.core.width,lambda v:self.setdim("width",v)); self.row(l,"Altura",self.core.height,lambda v:self.setdim("height",v)); self.row(l,"Profundidade",self.core.depth,lambda v:self.setdim("depth",v)); self.button(l,"Montagem: Lateral Passante / Base Passante",self.toggle_assembly)
        for k,n in (("lateralEsq","Lateral esquerda"),("lateralDir","Lateral direita"),("baseInf","Base inferior"),("baseSup","Base superior"),("fundo","Fundo"),("rodape","Rodapé")):
            c=QCheckBox(n); c.setChecked(self.core.structure[k]); c.stateChanged.connect(lambda v,k=k:self.setstructure(k,v)); l.addWidget(c)
        self.button(l,"Adicionar caixa padrão",self.quick_build)
    def tab_divisions(self,l): self.button(l,"+ Inserir divisória",self.add_divider); self.button(l,"+ Inserir prateleira",self.add_shelf); self.button(l,"Matriz 2×1",lambda:(self.add_divider(),self.add_shelf(),self.add_shelf())); self.div_label=QLabel(); l.addWidget(self.div_label)
    def tab_drawers(self,l): self.button(l,"+ Inserir / atualizar 4 gavetas",self.add_drawers)
    def tab_internals(self,l):
        for t in ("cabideiro","calceiro","sapateira","maleiro"): self.button(l,"+ "+t.title(),lambda _,t=t:self.core.internos.append({"id":self.core.uid("int"),"bayIndex":self.core.selected_bay,"tipo":t,"z":400}) or self.render())
    def tab_doors(self,l): self.button(l,"Alternar portas de abrir",lambda:self.toggle_bool("hinged"))
    def tab_sliding(self,l): self.button(l,"Alternar porta deslizante",lambda:self.toggle_bool("sliding")); self.button(l,"Abrir / fechar porta",lambda:self.toggle_open("sliding"))
    def tab_back(self,l): self.button(l,"Alternar fundo",lambda:self.setstructure("fundo",not self.core.structure["fundo"]))
    def setdim(self,k,v):
        try:
            upper = 1500 if k == "depth" else 6000 if k == "width" else 4000
            lower = 150 if k == "depth" else 200
            setattr(self.core, k, max(lower, min(upper, int(float(v)))))
            self.render()
        except ValueError:
            pass
    def setstructure(self,k,v): self.core.structure[k]=bool(v); self.render()
    def toggle_assembly(self): self.core.assembly="BASE_PASSANTE" if self.core.assembly=="LATERAL_PASSANTE" else "LATERAL_PASSANTE"; self.render()
    def toggle_bool(self,k): self.core.__dict__[k]["enabled"]=not self.core.__dict__[k]["enabled"]; self.render()
    def toggle_open(self,k): self.core.__dict__[k]["isOpen"]=not self.core.__dict__[k]["isOpen"]; self.render()
    def quick_build(self): self.core.quick_build(); self.render()
    def reset(self): self.core.reset(); self.render()
    def add_divider(self): self.core.add_divider(); self.render()
    def add_shelf(self): self.core.add_shelf(); self.render()
    def add_drawers(self): self.core.add_drawers(); self.render()
    def item_clicked(self,item,p):
        if item is None: return
        if item.data(0)=="dimension": self.start_dimension(item.data(1),p); return
        kind,ident=item.data(0),item.data(1)
        if kind in ("vdiv","shelf","drawerBank"): self.core.selected={"type":kind,"id":ident}; self.render(); self.tabs.setCurrentIndex(1 if kind in ("vdiv","shelf") else 2); self.statusBar().showMessage(f"Selecionado: {kind} {ident}. Clique direito ou Delete para excluir")
    def delete_selected(self):
        if self.core.delete_selected(): self.render(); self.statusBar().showMessage("Peça excluída")
        else: self.statusBar().showMessage("Nenhuma peça selecionada")
    def start_dimension(self,kind,pos):
        if self.inline: self.inline.close()
        value=self.core.width if kind=="width" else self.core.height if kind=="height" else self.gap_value(kind)
        def commit(v): self.commit_dimension(kind,v)
        self.inline=InlineEditor(self.front if kind!="depth" else self.side,pos,value,commit,self)
    def gap_value(self,kind):
        s=self.core.selected
        if not s:return 0
        ib=self.core.inner();
        if s["type"]=="vdiv":
            d=next(x for x in self.core.vertical_dividers if x["id"]==s["id"]); arr=sorted(self.core.vertical_dividers,key=lambda x:x["x"]); i=arr.index(d); left=0 if i==0 else arr[i-1]["x"]+arr[i-1]["thickness"]/2; right=ib["width"] if i==len(arr)-1 else arr[i+1]["x"]-arr[i+1]["thickness"]/2; return d["x"]-d["thickness"]/2-left if kind=="vleft" else right-d["x"]-d["thickness"]/2
        sh=next(x for x in self.core.shelves if x["id"]==s["id"]); arr=sorted([x for x in self.core.shelves if x["bayIndex"]==sh["bayIndex"]],key=lambda x:x["z"]); i=arr.index(sh); bot=0 if i==0 else arr[i-1]["z"]+arr[i-1]["thickness"]/2; top=ib["height"] if i==len(arr)-1 else arr[i+1]["z"]-arr[i+1]["thickness"]/2; return sh["z"]-sh["thickness"]/2-bot if kind=="sbot" else top-sh["z"]-sh["thickness"]/2
    def commit_dimension(self,kind,v):
        v=int(round(v)); ib=self.core.inner()
        if kind=="width": self.core.width=max(200,min(6000,v))
        elif kind=="height": self.core.height=max(200,min(4000,v))
        elif self.core.selected and self.core.selected["type"]=="vdiv":
            d=next(x for x in self.core.vertical_dividers if x["id"]==self.core.selected["id"]); arr=sorted(self.core.vertical_dividers,key=lambda x:x["x"]); i=arr.index(d); left=0 if i==0 else arr[i-1]["x"]+arr[i-1]["thickness"]/2; right=ib["width"] if i==len(arr)-1 else arr[i+1]["x"]-arr[i+1]["thickness"]/2; d["x"]=max(left+40,min(right-40,left+v+d["thickness"]/2)) if kind=="vleft" else max(left+40,min(right-40,right-v-d["thickness"]/2))
        elif self.core.selected:
            sh=next(x for x in self.core.shelves if x["id"]==self.core.selected["id"]); arr=sorted([x for x in self.core.shelves if x["bayIndex"]==sh["bayIndex"]],key=lambda x:x["z"]); i=arr.index(sh); bot=0 if i==0 else arr[i-1]["z"]+arr[i-1]["thickness"]/2; top=ib["height"] if i==len(arr)-1 else arr[i+1]["z"]-arr[i+1]["thickness"]/2; sh["z"]=max(bot+40,min(top-40,bot+v+sh["thickness"]/2)) if kind=="sbot" else max(bot+40,min(top-40,top-v-sh["thickness"]/2))
        self.render()
    def text(self,scene,x,y,s,color="#2563eb",size=11): t=QGraphicsTextItem(str(s)); t.setDefaultTextColor(QColor(color)); t.setFont(QFont("Segoe UI",size,QFont.Bold)); t.setPos(x,y); scene.addItem(t); return t
    def dim(self,scene,kind,pos,value,vertical=False):
        pen=QPen(QColor("#2563eb"),1.5); line=QGraphicsLineItem(pos.x()-40,pos.y(),pos.x()+40,pos.y()) if not vertical else QGraphicsLineItem(pos.x(),pos.y()-40,pos.x(),pos.y()+40); line.setPen(pen); line.setData(0,"dimension"); line.setData(1,kind); scene.addItem(line); t=self.text(scene,pos.x()-30 if not vertical else pos.x()+8,pos.y()-12 if not vertical else pos.y()-25,f"{round(value)} mm"); t.setData(0,"dimension"); t.setData(1,kind); return t
    def render_front(self):
        s=self.front.scene(); s.clear(); s.setSceneRect(0,0,1300,850); ib=self.core.inner(); x0,y0,scale=180,110,min(900/max(300,self.core.width),600/max(300,self.core.height)); w,h=self.core.width*scale,self.core.height*scale
        self.dim(s,"width",QPointF(x0+w/2,45),self.core.width); self.dim(s,"height",QPointF(x0+w+80,y0+h/2),self.core.height,True)
        outer=QGraphicsRectItem(x0,y0,w,h); s.addItem(outer); outer.setPen(QPen(QColor("#475569"),2)); outer.setBrush(Qt.NoBrush)
        if self.core.has_structure():
            for k,rx in (("lateralEsq",(0,0,self.core.thickness["lateralEsq"]*scale,h)),("lateralDir",(w-self.core.thickness["lateralDir"]*scale,0,self.core.thickness["lateralDir"]*scale,h)),("baseInf",(0,h-self.core.thickness["baseInf"]*scale,w,self.core.thickness["baseInf"]*scale)),("baseSup",(0,0,w,self.core.thickness["baseSup"]*scale))):
                if self.core.structure[k]: s.addItem(Piece(QRectF(x0+rx[0],y0+rx[1],rx[2],rx[3]),k,k))
            for i,d in enumerate(self.core.vertical_dividers):
                x=x0+(ib["left"]+d["x"])*scale; s.addItem(Piece(QRectF(x-d["thickness"]*scale/2,y0+ib["bottom"]*scale,d["thickness"]*scale,ib["height"]*scale),"vdiv",d["id"],self.core.selected=={"type":"vdiv","id":d["id"]}))
            for sh in self.core.shelves:
                b=self.core.bays()[sh["bayIndex"]]; x=x0+(ib["left"]+b["xStart"])*scale; y=y0+(self.core.height-ib["bottom"]-sh["z"])*scale; s.addItem(Piece(QRectF(x,y-sh["thickness"]*scale/2,b["width"]*scale,sh["thickness"]*scale),"shelf",sh["id"],self.core.selected=={"type":"shelf","id":sh["id"]}))
            if self.core.selected and self.core.selected["type"]=="vdiv":
                d=next((x for x in self.core.vertical_dividers if x["id"]==self.core.selected["id"]),None); idx=sorted(self.core.vertical_dividers,key=lambda x:x["x"]).index(d); arr=sorted(self.core.vertical_dividers,key=lambda x:x["x"]); left=0 if idx==0 else arr[idx-1]["x"]+arr[idx-1]["thickness"]/2; right=ib["width"] if idx==len(arr)-1 else arr[idx+1]["x"]-arr[idx+1]["thickness"]/2; self.dim(s,"vleft",QPointF(x0+(ib["left"]+left+d["x"]-d["thickness"]/2)/2*scale,y0+ib["bottom"]*scale+30),d["x"]-d["thickness"]/2-left); self.dim(s,"vright",QPointF(x0+(ib["left"]+d["x"]+d["thickness"]/2+right)/2*scale,y0+ib["bottom"]*scale+60),right-d["x"]-d["thickness"]/2)
            if self.core.selected and self.core.selected["type"]=="shelf":
                sh=next(x for x in self.core.shelves if x["id"]==self.core.selected["id"]); self.dim(s,"sbot",QPointF(x0+40,y0+h-80),self.gap_value("sbot"),True); self.dim(s,"stop",QPointF(x0+80,y0+80),self.gap_value("stop"),True)
        self.front.fitInView(s.itemsBoundingRect().adjusted(-100,-80,100,80),Qt.KeepAspectRatio)
    def render_side(self):
        s=self.side.scene(); s.clear(); s.setSceneRect(0,0,800,850); self.text(s,40,35,"CORTE LATERAL", "#64748b",10); x,y,sc=100,110,min(500/max(300,self.core.depth),600/max(300,self.core.height)); s.addItem(QGraphicsRectItem(x,y,self.core.depth*sc,self.core.height*sc)); self.dim(s,"depth",QPointF(x+self.core.depth*sc/2,y+self.core.height*sc+55),self.core.depth); self.side.fitInView(s.itemsBoundingRect().adjusted(-80,-80,80,80),Qt.KeepAspectRatio)
    def render(self):
        self.render_front(); self.render_side(); self.sel_label.setText("Seleção: "+(f"{self.core.selected['type']} ({self.core.selected['id']})" if self.core.selected else "Nenhuma")); self.div_label.setText(f"Peças: {len(self.core.vertical_dividers)} divisórias · {len(self.core.shelves)} prateleiras"); self.statusBar().showMessage(f"Armário {self.core.width} × {self.core.height} × {self.core.depth} mm · Zoom: roda do mouse · Pan: botão central")
    def show_json(self):
        d=QDialog(self); d.setWindowTitle("JSON Paramétrico CAFF MOB"); d.resize(760,600); l=QVBoxLayout(d); t=QPlainTextEdit(); t.setPlainText(json.dumps(self.core.payload(),ensure_ascii=False,indent=2)); l.addWidget(t); b=QDialogButtonBox(QDialogButtonBox.Close); b.rejected.connect(d.reject); l.addWidget(b); d.exec()

if __name__=="__main__":
    app=QApplication(sys.argv); w=Editor(); w.show(); sys.exit(app.exec())
