class Registry :
    def __init__(self):
        self.materialDict       = {}
        self.solidDict          = {}
        self.logicalVolumeDict  = {}
        self.assemblyVolumeDict = {}
        self.physicalVolumeDict = {}

    def addSolid(self, name, usolid):
        self.solidDict[name] = usolid.Path()

    def findSolid(self, name):
        if name in self.solidDict:
            return self.solidDict[name]