# lecture du fichier et construction d'un objet etree
with open("ilcf21a15.tei",mode="rb") as f:
     tree = etree.parse(f)

# lancement de xpath pour récupérer la liste des seg (dans le namespace tei)
ns = {"tei": "http://www.tei-c.org/ns/1.0"}
segs = tree.xpath("//tei:seg", namespaces=ns)

# parcours des éléments seg
for seg in segs:
     print (seg.text)

""" Problème : étant donné un segment seg="j'aimerais manger une bolo"
et une liste de tokens = ["j'","aimerais","manger","bolo"]
calculer pour chaque token, son id, son offset et son spaceafter
toks = [    {
             "ID":"1",
             "FORM":"j'",
             "OFFSET"0,1)
             },
             ...
         ]
"""
seg="j'aimerais manger une bolo"
tokens = ["j'","aimerais","manger","bolo"]

toks=[]
start=0
i=1
for token in tokens :
     # recherche de token dans seg à la position start
     m=re.search(re.escape(token),seg,start)
     if m:
         tok={
             "ID":i,
             "FORM":token,
             "OFFSET" : (m.start(),m.start()+len(token)),
             "SpaceAfter" : "Yes" if seg[start+len(token)+1]==" " else "No"}
         start=m.start()+len(token)+1
     else:
         print ("Problème : la tokenisation ne correspond pas au segment")
     i+=1