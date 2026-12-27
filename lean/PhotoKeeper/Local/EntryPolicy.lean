import PhotoKeeper.Layout

namespace PhotoKeeper.Local

inductive EntryAction where | visit | descend | skip
  deriving DecidableEq, Repr

def skipName (n : ByteArray) : Bool := ".photo-keeper".toUTF8.data.toList.isPrefixOf n.data.toList

def classify (recursive : Bool) (excluded : List ByteArray) (kind : String) (name : ByteArray) : EntryAction :=
  if kind == "directory" then
    if recursive && !excluded.contains name then .descend else .skip
  else if kind == "file" && !skipName name then .visit
  else .skip

end PhotoKeeper.Local
