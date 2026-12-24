// Recognizes the files the player drops and reads the Xbox 360 disc image.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;

namespace Sw2Launcher
{
    public enum SourceKind { Iso, Update, Dlc }

    // An error with a text of Texts.cs, so it is shown in the chosen language.
    public class UserError : Exception
    {
        public readonly string Key;
        public readonly object[] Args;
        public UserError(string key, params object[] args) : base(key) { Key = key; Args = args; }
    }

    public class Source
    {
        public SourceKind Kind;
        public string Path;
        public int Packages;  // DLC packages in the folder.
    }

    public static class Inspector
    {
        const uint TitleId = 0x4B4F07D5, MediaId = 0x6EBE8410;
        const uint DlcType = 2, UpdateType = 0xB0000;
        const int MaxFiles = 20000;

        // Finds everything useful in a dropped file or folder.
        public static List<Source> Inspect(string path)
        {
            var result = new List<Source>();
            if (File.Exists(path))
            {
                uint type;
                if (DiscImage.IsDisc(path))
                {
                    CheckDisc(path);
                    result.Add(new Source { Kind = SourceKind.Iso, Path = path });
                }
                else if (ReadPackage(path, out type))
                {
                    if (type == UpdateType) result.Add(new Source { Kind = SourceKind.Update, Path = path });
                    else if (type == DlcType) throw new UserError("err.dlcfile");
                    else throw new UserError("err.unknown", Path.GetFileName(path));
                }
                else throw new UserError("err.unknown", Path.GetFileName(path));
                return result;
            }
            if (!Directory.Exists(path)) throw new UserError("err.missing", path);
            var folder = Path.GetFullPath(path);
            if (Path.GetPathRoot(folder) == folder) throw new UserError("err.drive");

            int dlc = 0;
            bool hasXl = false;
            foreach (var file in Files(folder).Take(MaxFiles))
            {
                uint type;
                try
                {
                    if (ReadPackage(file, out type))
                    {
                        if (type == DlcType)
                        {
                            dlc++;
                            hasXl = hasXl || ContainsXl(file);
                        }
                        else if (type == UpdateType && !result.Any(s => s.Kind == SourceKind.Update))
                            result.Add(new Source { Kind = SourceKind.Update, Path = file });
                    }
                    else if (file.EndsWith(".iso", StringComparison.OrdinalIgnoreCase) &&
                             DiscImage.IsDisc(file) && !result.Any(s => s.Kind == SourceKind.Iso))
                    {
                        CheckDisc(file);
                        result.Add(new Source { Kind = SourceKind.Iso, Path = file });
                    }
                }
                catch (UserError) { }  // Another game or update in the same folder.
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
            if (hasXl) result.Add(new Source { Kind = SourceKind.Dlc, Path = folder, Packages = dlc });
            else if (dlc > 0 && result.Count == 0) throw new UserError("err.noxl", dlc);
            if (result.Count == 0) throw new UserError("err.emptyfolder", Path.GetFileName(folder));
            return result;
        }

        static IEnumerable<string> Files(string folder)
        {
            var pending = new Stack<string>();
            pending.Push(folder);
            while (pending.Count > 0)
            {
                var current = pending.Pop();
                string[] files, folders;
                try
                {
                    files = Directory.GetFiles(current);
                    folders = Directory.GetDirectories(current);
                }
                catch (IOException) { continue; }
                catch (UnauthorizedAccessException) { continue; }
                foreach (var file in files) yield return file;
                foreach (var child in folders)
                    if ((File.GetAttributes(child) & FileAttributes.ReparsePoint) == 0) pending.Push(child);
            }
        }

        public static uint Big(byte[] data, int at)
        {
            return (uint)(data[at] << 24 | data[at + 1] << 16 | data[at + 2] << 8 | data[at + 3]);
        }

        // Reads the header of an STFS package. Throws when it is of another game or update.
        static bool ReadPackage(string path, out uint type)
        {
            type = 0;
            var header = new byte[0x400];
            using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
                if (!DiscImage.Fill(file, header, header.Length)) return false;
            var magic = Encoding.ASCII.GetString(header, 0, 4);
            if (magic != "LIVE" && magic != "PIRS" && magic != "CON ") return false;
            if (Big(header, 0x360) != TitleId) throw new UserError("err.othergame", Path.GetFileName(path));
            type = Big(header, 0x344);
            if (type == UpdateType && (Big(header, 0x354) != MediaId || Big(header, 0x358) != 3))
                throw new UserError("err.otherupdate");
            return true;
        }

        // The file table of a package is near its start.
        static bool ContainsXl(string path)
        {
            var name = Encoding.ASCII.GetBytes("SW2XL_US.dll");
            using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite))
            {
                var data = new byte[(int)Math.Min(file.Length, 4 << 20)];
                if (!DiscImage.Fill(file, data, data.Length)) return false;
                for (int i = Array.IndexOf(data, name[0]); i >= 0 && i + name.Length <= data.Length;
                     i = Array.IndexOf(data, name[0], i + 1))
                {
                    int n = 1;
                    while (n < name.Length && data[i + n] == name[n]) n++;
                    if (n == name.Length) return true;
                }
            }
            return false;
        }

        static void CheckDisc(string path)
        {
            using (var disc = new DiscImage(path))
            {
                var entry = disc.Files.FirstOrDefault(f => f.Path.Equals("default.xex", StringComparison.OrdinalIgnoreCase));
                if (entry == null) throw new UserError("err.otheriso");
                var xex = disc.ReadStart(entry, 0x10000);
                uint title = 0, media = 0;
                if (xex.Length > 0x18 && Encoding.ASCII.GetString(xex, 0, 4) == "XEX2")
                {
                    uint count = Big(xex, 0x14);
                    for (int i = 0; i < count && 0x20 + 8 * i <= xex.Length; i++)
                    {
                        if (Big(xex, 0x18 + 8 * i) != 0x40006) continue;  // Execution info.
                        uint at = Big(xex, 0x1C + 8 * i);
                        if (at + 16 > xex.Length) break;
                        media = Big(xex, (int)at);
                        title = Big(xex, (int)at + 12);
                    }
                }
                if (title != TitleId) throw new UserError("err.otheriso");
                if (media != MediaId) throw new UserError("err.otherregion");
            }
        }
    }

    // Reads the GDFX file system of Xbox 360 discs.
    public sealed class DiscImage : IDisposable
    {
        public class Entry { public string Path; public long Offset; public long Size; }

        static readonly long[] GameOffsets = { 0, 0xFB20, 0x20600, 0x2080000, 0xFD90000 };
        const int Sector = 2048;
        readonly FileStream stream;
        readonly long start;
        public readonly List<Entry> Files = new List<Entry>();

        public static bool Fill(Stream stream, byte[] data, int count)
        {
            int done = 0;
            while (done < count)
            {
                int read = stream.Read(data, done, count - done);
                if (read == 0) return false;
                done += read;
            }
            return true;
        }

        static FileStream Open(string path)
        {
            return new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 16, FileOptions.SequentialScan);
        }

        static long FindStart(FileStream stream)
        {
            var magic = new byte[20];
            foreach (var offset in GameOffsets)
            {
                stream.Position = offset + 32 * Sector;
                if (Fill(stream, magic, magic.Length) && Encoding.ASCII.GetString(magic) == "MICROSOFT*XBOX*MEDIA") return offset;
            }
            return -1;
        }

        public static bool IsDisc(string path)
        {
            using (var stream = Open(path)) return FindStart(stream) >= 0;
        }

        public DiscImage(string path)
        {
            stream = Open(path);
            try
            {
                start = FindStart(stream);
                if (start < 0) throw new UserError("err.badiso");
                var root = Read(start + 32 * Sector + 20, 8);
                ReadFolder(BitConverter.ToUInt32(root, 0), BitConverter.ToUInt32(root, 4), "", 0);
            }
            catch
            {
                stream.Dispose();
                throw;
            }
        }

        byte[] Read(long offset, long count)
        {
            if (offset < 0 || count < 0 || offset + count > stream.Length) throw new UserError("err.badiso");
            var data = new byte[count];
            stream.Position = offset;
            if (!Fill(stream, data, data.Length)) throw new UserError("err.badiso");
            return data;
        }

        void ReadFolder(uint sector, uint size, string parent, int depth)
        {
            if (size == 0) return;
            if (size > 32 << 20 || depth > 32) throw new UserError("err.badiso");
            var table = Read(start + (long)sector * Sector, size);
            var pending = new Stack<int>();
            var seen = new HashSet<int>();
            pending.Push(0);
            while (pending.Count > 0)
            {
                int at = pending.Pop() * 4;
                if (at + 14 > table.Length || !seen.Add(at)) throw new UserError("err.badiso");
                int left = BitConverter.ToUInt16(table, at), right = BitConverter.ToUInt16(table, at + 2);
                int length = table[at + 13];
                if (at + 14 + length > table.Length) throw new UserError("err.badiso");
                var name = Encoding.GetEncoding(1252).GetString(table, at + 14, length);
                // A name must not leave the destination folder.
                if (name.Length == 0 || name == "." || name == ".." || name.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)
                    throw new UserError("err.badiso");
                uint first = BitConverter.ToUInt32(table, at + 4), bytes = BitConverter.ToUInt32(table, at + 8);
                if ((table[at + 12] & 0x10) != 0)
                {
                    // The console update of the disc is not part of the game.
                    if (depth > 0 || name != "$SystemUpdate") ReadFolder(first, bytes, parent + name + "\\", depth + 1);
                }
                else Files.Add(new Entry { Path = parent + name, Offset = start + (long)first * Sector, Size = bytes });
                if (left != 0) pending.Push(left);
                if (right != 0) pending.Push(right);
            }
        }

        public byte[] ReadStart(Entry entry, int count)
        {
            return Read(entry.Offset, Math.Min(entry.Size, count));
        }

        // Extracts every file. default.xex goes last: it marks a complete extraction,
        // so an interrupted one continues with the files that are missing.
        public void Extract(string destination, CancellationToken cancel, Action<long, long, string> progress)
        {
            long total = Files.Sum(f => f.Size), done = 0;
            var buffer = new byte[4 << 20];
            foreach (var entry in Files.OrderBy(f => f.Path.Equals("default.xex", StringComparison.OrdinalIgnoreCase)).ThenBy(f => f.Offset))
            {
                var target = Path.Combine(destination, entry.Path);
                var info = new FileInfo(target);
                if (info.Exists && info.Length == entry.Size)
                {
                    done += entry.Size;
                    continue;
                }
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                var partial = target + ".partial";
                if (entry.Offset + entry.Size > stream.Length) throw new UserError("err.badiso");
                stream.Position = entry.Offset;
                using (var output = new FileStream(partial, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 16))
                {
                    long left = entry.Size;
                    while (left > 0)
                    {
                        cancel.ThrowIfCancellationRequested();
                        int count = (int)Math.Min(left, buffer.Length);
                        if (!Fill(stream, buffer, count)) throw new UserError("err.badiso");
                        output.Write(buffer, 0, count);
                        left -= count;
                        done += count;
                        progress(done, total, entry.Path);
                    }
                }
                if (info.Exists) File.Delete(target);
                File.Move(partial, target);
            }
        }

        public void Dispose() { stream.Dispose(); }
    }
}
