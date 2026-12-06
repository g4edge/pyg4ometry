class Registry :
    def __init__(self):
        self.materialDict       = {}
        self.solidDict          = {}
        self.logicalVolumeDict  = {}
        self.assemblyVolumeDict = {}
        self.physicalVolumeDict = {}

    def addSolid(self, name, usolid):
        self.solidDict[name] = usolid.GetPrim().GetPath()

    def findSolid(self, name):
        if name in self.solidDict:
            return self.solidDict[name]
        return None

    def addLogicalVolume(self, name, ulogical):
        self.logicalVolumeDict[name] = ulogical.GetPrim().GetPath()

    def findLogicalVolume(self, name):
        if name in self.logicalVolumeDict:
            return self.logicalVolumeDict[name]
        return None

    def print(self):
        print(self.solidDict)
        print(self.logicalVolumeDict)