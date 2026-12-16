import importlib
import os
import json
import re


class _LazySoundFile:
    """Import soundfile only once an audio file is actually opened."""

    def __getattr__(self, name):
        return getattr(importlib.import_module("soundfile"), name)


sf = _LazySoundFile()

class AudioManagerException(Exception):
    pass


# Delete a file but don't error if it doesn't exist
def delete_file(path):
    try:
        os.remove(path)
    except OSError:
        pass


# Determine if a folder is a valid decomp repo
def validate_decomp(path):
    # Check if Makefile exists in the folder
    if not os.path.exists(os.path.join(path, "Makefile")):
        raise AudioManagerException("Invalid decomp folder - no Makefile")
    # Check if include/seq_ids.h exists
    if not os.path.exists(os.path.join(path, "include", "seq_ids.h")):
        raise AudioManagerException("Invalid decomp folder - no include/seq_ids.h")
    if not os.path.exists(os.path.join(path, "include", "sounds.h")):
        raise AudioManagerException("Invalid decomp folder - no include/sounds.h")


# Determine if a string is a valid symbol or file name
def validate_name(name, whichName):
    allowedCharacters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"
    for char in name:
        if char not in allowedCharacters:
            raise AudioManagerException("Invalid character '%s' in %s" % (char, whichName))
    if len(name) == 0:
        raise AudioManagerException("%s cannot be empty" % whichName.capitalize())

def validate_int(value, field):
    try:
        return int(value)
    except ValueError:
        raise AudioManagerException(f"{field} must be an integer")

def validate_float(value, field):
    try:
        return float(value)
    except ValueError:
        raise AudioManagerException(f"{field} must be a number")

def load_json(path): # strips // comments
    with open(path, 'r') as f:
        content = f.read()
    content = re.sub(r'//.*$', '', content, flags=re.MULTILINE)
    content = re.sub("/\\*.*?\\*/", "", content, flags=re.DOTALL)
    return json.loads(content)

def get_new_name(name, inUseFunc, prefix=None):
    # Strip numbers from right side of name
    if prefix is not None:
        if not name.startswith(prefix):
            name = prefix + name
    if not inUseFunc(name):
        return name
    num = ""
    while name[-1].isdigit():
        num = name[-1] + num
        name = name[:-1]
    # Determine new name
    i = int(num) if num else 2
    while True:
        newName = name + str(i)
        if not inUseFunc(newName):
            return newName
        i += 1

def check_names_for_duplicates(decomp, seqId, seqName=None, soundbankName=None, sampleName=None):
    # Check if sequence name is a duplicate
    if seqName is not None:
        seqIdsPath = os.path.join(decomp, "include", "seq_ids.h")
        seqTable = load_table(seqIdsPath, "enum SeqId")
        for id, (seq, _) in enumerate(seqTable):
            if seqName == seq and id != seqId:
                raise AudioManagerException("Sequence '%s' already exists" % seqName)
            
    # Sequence filename cannot be a duplicate as it needs the sequence ID
        
    # Check if soundbank name is a duplicate
    if soundbankName is not None:
        filename = soundbankName + ".json"
        destPath = os.path.join(decomp, "sound", "sound_banks", filename)
        if os.path.exists(destPath):
            raise AudioManagerException("Soundbank '%s' already exists" % filename)
        
    # Check if sample name is a duplicate
    if sampleName is not None:
        filenames = (sampleName + ".aiff", sampleName + "_1.aiff")
        for filename in filenames:
            destPath = os.path.join(decomp, "sound", "samples", "streamed_audio", filename)
            if os.path.exists(destPath):
                raise AudioManagerException("Sample '%s' already exists" % filename)


# Convert loop points from milliseconds to samples if required
def calculate_loops(file, loopBeginSamples, loopBeginMilli, loopEndSamples, loopEndMilli):
    begin = loopBeginSamples
    end = loopEndSamples

    with sf.SoundFile(file) as snd:
        sampleRate = snd.samplerate

    if loopBeginMilli is not None:
        begin = int(sampleRate * loopBeginMilli / 1000)
    if loopEndMilli is not None:
        end = int(sampleRate * loopEndMilli / 1000)

    return begin, end


# Process panning input and set defaults if necessary
def calculate_panning(pan, numChannels):
    if pan is None:
        if numChannels == 2:
            return (-63, 64)
        pan = 0

    if isinstance(pan, int):
        pan = [pan]
    if len(pan) == 1 and numChannels > 1:
        pan = pan * numChannels
    
    if len(pan) != numChannels:
        raise AudioManagerException("The number of panning values must be the same as the number of channels")
    for panVal in pan:
        if panVal < -63 or panVal > 64:
            raise AudioManagerException("Invalid pan value %d (must be between -63 and 64)" % pan)
    return pan

 
# Estimate the size of an audio file
def estimate_audio_size(audioPath):
    with sf.SoundFile(audioPath) as snd:
        nframes = len(snd)  # same as snd.frames
        nchannels = snd.channels
    size = nframes * nchannels * 9 / 16
    return size / 1048576


# Scan sequences.json to find the next available sequence ID
def find_new_seq_id(seqJson):
    id = 0
    for seqName in seqJson.keys():
        try:
            seqId = int(seqName[:2], 16)
        except ValueError:
            continue
        if seqId >= id:
            id = seqId + 1
    return id


# Scan sequences.json to build an array of all sequence filenames and enums
def scan_all_sequences(decomp):
    seqIdsPath = os.path.join(decomp, "include", "seq_ids.h")
    seqTable = load_table(seqIdsPath, "enum SeqId")

    seqJsonData = load_json(os.path.join(decomp, "sound", "sequences.json"))

    numSeqs = find_new_seq_id(seqJsonData) - 1
    allSeqs = [None] * numSeqs

    for seqName in seqJsonData.keys():
        try:
            seqId = int(seqName[:2], 16)
        except ValueError:
            continue
        if seqId == 0: continue
        allSeqs[seqId - 1] = (seqName[3:],seqTable[seqId][0])

    return allSeqs

# Find the sequences.json key belonging to a sequence ID
def find_sequence_key(sequencesData, seqId):
    prefix = "%02X" % seqId
    for key in sequencesData:
        if len(key) < 2 or key[:2].upper() != prefix:
            continue
        try:
            if int(key[:2], 16) == seqId:
                return key
        except ValueError:
            continue
    return None

# Get the list of sound banks used by a sequence
def get_sequence_banks(decomp, sequenceKey):
    sequencesPath = os.path.join(decomp, "sound", "sequences.json")
    data = load_json(sequencesPath)
    element = data.get(sequenceKey)
    if isinstance(element, list):
        return list(element)
    if isinstance(element, dict):
        return list(element.get("banks", []))
    return []

# Change the first (default) sound bank of a sequence
def set_sequence_primary_bank(decomp, sequenceKey, bankName):
    validate_name(bankName, "soundbank name")
    bankPath = os.path.join(decomp, "sound", "sound_banks", bankName + ".json")
    if not os.path.exists(bankPath):
        raise AudioManagerException("Soundbank '%s' does not exist" % bankName)

    sequencesPath = os.path.join(decomp, "sound", "sequences.json")
    data = load_json(sequencesPath)
    element = data.get(sequenceKey)
    if isinstance(element, list):
        if element:
            element[0] = bankName
        else:
            element.append(bankName)
    elif isinstance(element, dict):
        banks = element.get("banks")
        if not isinstance(banks, list):
            banks = element["banks"] = []
        if banks:
            banks[0] = bankName
        else:
            banks.append(bankName)
    else:
        raise AudioManagerException("Sequence '%s' has no sound bank list" % sequenceKey)

    with open(sequencesPath, "w") as jsonFile:
        json.dump(data, jsonFile, indent=4)

# Rename a sequence without changing its ID. newFilename is the part after "<ID>_".
# newName is the enum name in seq_ids.h, if it should change too.
def rename_sequence(decomp, seqId, newFilename, newName=None):
    validate_name(newFilename, "sequence filename")
    if newName is not None:
        validate_name(newName, "sequence name")

    sequencesPath = os.path.join(decomp, "sound", "sequences.json")
    data = load_json(sequencesPath)
    oldKey = find_sequence_key(data, seqId)
    if oldKey is None:
        raise AudioManagerException("Sequence 0x%02X was not found" % seqId)

    newKey = "%02X_%s" % (seqId, newFilename)
    if newKey != oldKey:
        if newKey in data:
            raise AudioManagerException("Sequence '%s' already exists" % newKey)

        sequenceDir = os.path.join(decomp, "sound", "sequences", "us")
        oldFile = os.path.join(sequenceDir, oldKey + ".m64")
        newFile = os.path.join(sequenceDir, newKey + ".m64")
        if not os.path.exists(oldFile):
            raise AudioManagerException("Sequence file '%s.m64' was not found" % oldKey)
        if os.path.exists(newFile):
            raise AudioManagerException("Sequence file '%s.m64' already exists" % newKey)
        os.rename(oldFile, newFile)

        renamedData = {}
        for key, value in data.items():
            renamedData[newKey if key == oldKey else key] = value
        with open(sequencesPath, "w") as jsonFile:
            json.dump(renamedData, jsonFile, indent=4)

    if newName is not None:
        seqIdsPath = os.path.join(decomp, "include", "seq_ids.h")
        seqTable = load_table(seqIdsPath, "enum SeqId")
        if seqTable is None or seqId >= len(seqTable):
            raise AudioManagerException("Could not read the sequence table")

        if seqTable[seqId][0] != newName:
            seqTable[seqId] = (newName, "0x%02X" % seqId)
            save_table(seqIdsPath, "enum SeqId", seqTable)

    return newKey

# Locate and load a C table from a file
def load_table(tablePath, tableIdentifier):
    with open(tablePath, "r") as f:
        fileLines = f.readlines()

    inTable = False
    table = []

    for i in range(len(fileLines)):
        if not inTable:
            # Check for start of table
            if tableIdentifier in fileLines[i]:
                inTable = True
        else:
            # Check for end of table
            if "}" in fileLines[i]:
                break
            if fileLines[i].strip() == "" or fileLines[i].strip().startswith("//"): continue
            # Table line format: "    ENTRY, // COMMENT"
            # Extract only number and comment
            tableEntry = fileLines[i].split(",")[0].strip()

            comment = None
            if "//" in fileLines[i]: 
                comment = fileLines[i].split("//")[1].strip()

            table.append((tableEntry, comment))

    if len(table) == 0:
        return None
    return table


# Write a C table back to its file after being modified
def save_table(tablePath, tableIdentifier, table):

    with open(tablePath, "r") as f:
        fileLines = f.readlines()

    newLines = []
    i = 0
    while i < len(fileLines):
        if tableIdentifier in fileLines[i]:
            newLines.append(fileLines[i].strip())
            for j in range(len(table)):
                if table[j][1] is None:
                    newLines.append("    %s," % table[j][0])
                else:
                    newLines.append("    %s,  // %s" % (table[j][0], table[j][1]))
            while "}" not in fileLines[i]:
                i += 1
        newLines.append(fileLines[i][:-1])
        i += 1

    with open(tablePath, "w") as f:
        f.write("\n".join(newLines) + "\n")
