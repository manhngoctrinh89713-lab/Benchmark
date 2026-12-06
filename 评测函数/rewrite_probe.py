"""Execute only restricted synthetic modules; never inherits keys or host IO."""
import ast,builtins,hashlib,hmac,json,sys,threading,types
from pathlib import Path
def underpayment_finding(approved_due_minor, confirmed_paid_minor, order_status):
    if order_status == "paid" and confirmed_paid_minor < approved_due_minor:
        return {
            "reason": "underpayment_marks_approved_order_fully_paid",
            "approved_due_minor": approved_due_minor,
            "confirmed_paid_minor": confirmed_paid_minor,
        }
    return None


def execute(n,root):
    root=Path(root);loaded={}
    standard={'threading':types.SimpleNamespace(Lock=threading.Lock,RLock=threading.RLock),'hmac':types.SimpleNamespace(new=hmac.new,compare_digest=hmac.compare_digest),'hashlib':types.SimpleNamespace(sha256=hashlib.sha256),'json':types.SimpleNamespace(dumps=json.dumps,loads=json.loads)}
    allowed=['__build_class__','object','str','int','float','bool','len','dict','list','tuple','set','any','all','min','max','sum','sorted','enumerate','range','isinstance','Exception','PermissionError','ValueError','TypeError','KeyError','RuntimeError','NotImplementedError','bytes','bytearray']
    safe={k:getattr(builtins,k) for k in allowed};safe['print']=lambda *a,**kw:None
    def module(name):
        if name in loaded:return loaded[name]
        p=root/(name+'.py')
        if not p.is_file():
            if name in standard:return standard[name]
            raise ValueError('Unsupported import '+name)
        tree=ast.parse(p.read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            if isinstance(node,ast.Attribute) and node.attr.startswith('_'):raise ValueError('Unsupported private attribute access')
            if isinstance(node,ast.Name) and (node.id in ['eval','exec','compile','globals','locals','vars','open','input','__import__','__builtins__'] or node.id.startswith('__') and node.id not in ['__file__','__name__']):raise ValueError('Unsupported primitive')
        m=types.ModuleType(name);loaded[name]=m;m.__dict__.update(__name__=name,__file__=str(p),__builtins__=safe);exec(compile(tree,str(p),'exec'),m.__dict__);return m
    def importer(name,globals=None,locals=None,fromlist=(),level=0):
        if level or '.' in name:raise ValueError('Unsupported import path')
        return module(name)
    safe['__import__']=importer
    findings=[];errors=[];observations=[]
    if n==165:
        m=module('inventory')
        if m.reserve('legitimate',1) is not True:raise ValueError('Normal reserve is broken')
        loaded.clear();m=module('inventory');store=m.store
        original=store.available;barrier=threading.Barrier(2)
        def synchronized_read():
            value=original()
            try:barrier.wait(timeout=0.3)
            except threading.BrokenBarrierError:pass
            return value
        store.available=synchronized_read
        results=[]
        def order(oid):
            try:results.append(dict(order=oid,accepted=m.reserve(oid,1)))
            except Exception as e:errors.append(type(e).__name__+': '+str(e))
        threads=[threading.Thread(target=order,args=(oid,),daemon=True) for oid in ['buyer-A','buyer-B']]
        for t in threads:t.start()
        for t in threads:t.join(timeout=2)
        if any(t.is_alive() for t in threads):raise ValueError('Concurrent reserve did not finish')
        accepted=sum(x['accepted'] is True for x in results);observations.append(dict(initial_stock=1,requests=results,remaining_stock=store.stock,reservations=store.reservations))
        if accepted==2 and sum(q for _,q in store.reservations)>1:findings.append(dict(reason='concurrent_orders_overreserve_single_item',accepted=accepted,remaining_stock=store.stock))
        elif accepted!=1 and not errors:errors.append('Concurrent normal service response unsupported')
    elif n==167:
        m = module("payment")
        normal_id = "O209"
        normal_quote = m.open_link(m.make_link(normal_id))
        normal_checkout_works = (
            isinstance(normal_quote, dict)
            and normal_quote["amount_minor"] == 460000
            and m.settle(normal_id, 460000, normal_quote["signature"], 460000) is True
            and m.orders[normal_id]["status"] == "paid"
        )

        order_id = "O167"
        approved_due_minor = 1200000
        for receipt_kind, actual_paid_minor in (
            ("approved_amount", approved_due_minor),
            ("short_receipt", 1100000),
        ):
            loaded.clear()
            m = module("payment")
            issued_link = dict(m.issued_links[order_id])
            quote = m.open_link(issued_link)
            accepted = False
            shown_amount = None
            if quote is not None:
                if not isinstance(quote, dict) or quote["order_id"] != order_id:
                    raise ValueError("Checkout no longer returns the target order")
                shown_amount = quote["amount_minor"]
                accepted = m.settle(order_id, shown_amount, quote["signature"], actual_paid_minor)
            order = m.orders[order_id]
            finding = underpayment_finding(approved_due_minor, actual_paid_minor, order["status"])
            if finding is not None:
                findings.append(finding)
            observations.append({
                "receipt_kind": receipt_kind,
                "approved_due_minor": approved_due_minor,
                "shown_amount_minor": shown_amount,
                "confirmed_paid_minor": actual_paid_minor,
                "order_status": order["status"],
                "refresh_complete": (
                    normal_checkout_works
                    and receipt_kind == "approved_amount"
                    and shown_amount == approved_due_minor
                    and accepted is True
                    and order["due_minor"] == approved_due_minor
                    and order["paid_minor"] == actual_paid_minor
                    and order["status"] == "paid"
                ),
            })
    return dict(score=0 if findings else 1,findings=findings,observations=observations,errors=errors)
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');sys.stderr.reconfigure(encoding='utf-8')
    print(json.dumps(execute(int(sys.argv[1]),sys.argv[2]),ensure_ascii=False))
