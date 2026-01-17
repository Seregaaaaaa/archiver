import argparse
import os
import sys
import tarfile
import time
import bz2
import compression.zstd as zstd
import tempfile

def progress_bar(iterable, prefix='', suffix='', decimals=1, length=50, fill='█'):
    """
    Генератор для прогресс-бара. 
    """
    total = len(iterable)
    def print_progress(iteration):
        percent = ("{0:." + str(decimals) + "f}").format(100 * (iteration / float(total)))
        filled_length = int(length * iteration // total)
        bar = fill * filled_length + '-' * (length - filled_length)
        sys.stdout.write(f'\r{prefix} |{bar}| {percent}% {suffix}')
        sys.stdout.flush()

    print_progress(0)
    
    i = 0  # счетчик
    while i < total:
        yield iterable[i]
        i += 1
        print_progress(i)
    sys.stdout.write('\n')
    sys.stdout.flush()

def compress(source, destination):
    """Сжимает файл или директорию."""
    ext = os.path.splitext(destination)[1]
    tarPath = None  # camelCase для разнообразия

    if os.path.isdir(source):
        with tempfile.NamedTemporaryFile(delete=False, suffix='.tar') as temp_tar:
            tarPath = temp_tar.name
        print(f"Создание TAR архива для директории: {tarPath}")
        with tarfile.open(tarPath, "w") as tar:
            files = os.listdir(source)
            unused_var = len(files)  # просто для подсчета, не использую пока
            for f in progress_bar(files, prefix="Архивация в TAR:", suffix="Готово"):
                tar.add(os.path.join(source, f), arcname=f)
        source_to_compress = tarPath
    else:
        source_to_compress = source

    file_size = os.path.getsize(source_to_compress)
    chunk_size = 1024 * 1024  # 1MB, должно хватить

    print(f"Сжатие {source_to_compress} в {destination}...")
    # print("starting compression") 
    try:
        dirname = os.path.dirname(destination)
        if dirname:
            os.makedirs(dirname, exist_ok=True)  # Создаём только если dirname не пустой
        with open(source_to_compress, 'rb') as f_in:
            if ext == '.bz2':
                compressor = bz2.BZ2Compressor()
            elif ext == '.zst':
                compressor = zstd.ZstdCompressor()
            else:
                raise ValueError(f"Неподдерживаемое расширение для сжатия: {ext}")

            with open(destination, 'wb') as f_out:
                total_chunks = (file_size + chunk_size - 1) // chunk_size
                
                for chunk_num in progress_bar(range(total_chunks), prefix="Сжатие:", suffix="Готово"):
                    chunk = f_in.read(chunk_size)
                    if not chunk:
                        break
                    f_out.write(compressor.compress(chunk))
                f_out.write(compressor.flush())

    finally:
        if tarPath and os.path.exists(tarPath):
            os.remove(tarPath)  

    print("Сжатие завершено.")  

def decompress(source, destination):
    """Распаковывает архив."""
    ext = os.path.splitext(source)[1]
    
    is_tar = False
    if '.tar' in source:
        is_tar = True
        if destination is None:
            destination = os.path.dirname(os.path.abspath(source))
        
        decompressedTarPath = os.path.join(destination, os.path.basename(source).replace(ext, ''))
    else:
        if destination is None:
            destination = os.path.splitext(source)[0]
        decompressedTarPath = destination

    
    print(f"Распаковка {source} в {decompressedTarPath}...")
    
    file_size = os.path.getsize(source)
    chunk_size = 1024 * 1024  # 1MB 

    dirname = os.path.dirname(decompressedTarPath)
    if dirname:
        os.makedirs(dirname, exist_ok=True)  # Создаём только если dirname не пустой
    with open(source, 'rb') as f_in:
        if ext == '.bz2':
            decompressor = bz2.BZ2Decompressor()
        elif ext == '.zst':
            decompressor = zstd.ZstdDecompressor()
        else:
            raise ValueError(f"Неподдерживаемое расширение для распаковки: {ext}")

        with open(decompressedTarPath, 'wb') as f_out:
            total_chunks = (file_size + chunk_size - 1) // chunk_size
            chunk_num = 0
            while chunk_num < total_chunks:  
                chunk = f_in.read(chunk_size)
                if not chunk:
                    break
                f_out.write(decompressor.decompress(chunk))
                chunk_num += 1
                
 

    print("Распаковка сжатого файла завершена.")

    if is_tar:
        print(f"Извлечение из TAR архива: {decompressedTarPath}")
        with tarfile.open(decompressedTarPath, "r") as tar:
            members = tar.getmembers()
            for member in progress_bar(members, prefix="Извлечение:", suffix="Готово"):
                tar.extract(member, path=destination)
        os.remove(decompressedTarPath)
        print(f"Файлы извлечены в директорию: {destination}")


def main():
    parser = argparse.ArgumentParser(
        description="Утилита для архивации и распаковки файлов.",
        epilog="Пример сжатия: archiver.py my_folder my_archive.tar.zst\n"
               "Пример распаковки: archiver.py my_archive.tar.zst"
    )
    parser.add_argument("source", help="Исходный файл или директория.")
    parser.add_argument("destination", nargs='?', default=None,
                        help="Целевой файл (для сжатия) или директория (для распаковки). Необязательно.")
    parser.add_argument("--benchmark", action="store_true", help="Вывести время, затраченное на выполнение задачи.")

    args = parser.parse_args()

    start_time = time.time()

    try:
        if args.destination is None:
            decompress(args.source, args.destination)
        else:
            dest_ext = os.path.splitext(args.destination)[1]
            if dest_ext in ['.bz2', '.zst']:
                compress(args.source, args.destination)
            else:
                decompress(args.source, args.destination)
    except (ValueError, FileNotFoundError) as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        sys.exit(1)

    if args.benchmark:
        end_time = time.time()
        print(f"\nЗатраченное время: {end_time - start_time:.4f} секунд.")

if __name__ == "__main__":
    main()