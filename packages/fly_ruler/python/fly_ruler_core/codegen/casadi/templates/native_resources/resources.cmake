# Included from the generated project; no runtime downloads or Python dependency.
function(flyruler_resources target)
  set(root "${CMAKE_CURRENT_FUNCTION_LIST_DIR}")
  include("${root}/native_resources_config.cmake")
  if(CMAKE_C_BYTE_ORDER STREQUAL "BIG_ENDIAN")
    message(FATAL_ERROR "Native resource ABI v1 requires a little-endian target")
  endif()
  target_sources(${target} PRIVATE "${root}/native_resources.cpp")
  target_compile_features(${target} PUBLIC cxx_std_17)
  target_include_directories(${target} PUBLIC "${root}")
  if(FR_RESOURCE_MODE STREQUAL "external_npz")
    if(NOT WIN32 AND NOT CMAKE_SYSTEM_NAME MATCHES "^(Linux|Darwin)$")
      message(FATAL_ERROR "external_npz requires a supported target filesystem and C++17 filesystem; select embedded for MCU/NuttX")
    endif()
    target_sources(${target} PRIVATE
      "${root}/vendor/miniz/miniz.c"
      "${root}/vendor/miniz/miniz_zip.c"
      "${root}/vendor/miniz/miniz_tinfl.c")
    target_compile_definitions(${target} PRIVATE MINIZ_NO_ARCHIVE_WRITING_APIS
      MINIZ_NO_DEFLATE_APIS MINIZ_NO_ZLIB_APIS MINIZ_NO_ZLIB_COMPATIBLE_NAMES)
    add_custom_command(TARGET ${target} POST_BUILD
      COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "${root}/native_resources.npz" "$<TARGET_FILE_DIR:${target}>/native_resources.npz")
  elseif(FR_RESOURCE_MODE STREQUAL "embedded")
    if(NOT CMAKE_OBJCOPY)
      find_program(CMAKE_OBJCOPY NAMES llvm-objcopy objcopy REQUIRED)
    endif()
    if(WIN32)
      if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
        message(FATAL_ERROR "Embedded Windows resources require an x64 COFF toolchain")
      endif()
      set(format pe-x86-64)
      set(arch i386:x86-64)
      set(section .rdata)
    elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|AMD64|amd64)$")
      set(format elf64-x86-64)
      set(arch i386:x86-64)
      set(section .rodata)
    elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64)$")
      set(format elf64-littleaarch64)
      set(arch aarch64)
      set(section .rodata)
    elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "^(arm|ARM|cortex)")
      set(format elf32-littlearm)
      set(arch arm)
      set(section .rodata)
    else()
      message(FATAL_ERROR "Unsupported embedded resource object target: ${CMAKE_SYSTEM_PROCESSOR}")
    endif()
    set(object "${CMAKE_CURRENT_BINARY_DIR}/native_resources_data${CMAKE_C_OUTPUT_EXTENSION}")
    set(stack_options)
    if(NOT WIN32)
      file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/native_resources_stack" "")
      list(APPEND stack_options
        "--add-section" ".note.GNU-stack=${CMAKE_CURRENT_BINARY_DIR}/native_resources_stack"
        "--set-section-flags" ".note.GNU-stack=noload,readonly")
    endif()
    add_custom_command(OUTPUT "${object}"
      COMMAND "${CMAKE_OBJCOPY}" -I binary -O "${format}" -B "${arch}"
        --set-section-alignment .data=64
        --rename-section ".data=${section},alloc,load,readonly,data,contents"
        --redefine-sym "_binary_native_resources_bin_start=${FR_RESOURCE_SYMBOL}_start"
        --redefine-sym "_binary_native_resources_bin_end=${FR_RESOURCE_SYMBOL}_end"
        ${stack_options}
        native_resources.bin "${object}"
      DEPENDS "${root}/native_resources.bin" WORKING_DIRECTORY "${root}" VERBATIM)
    set_source_files_properties("${object}" PROPERTIES EXTERNAL_OBJECT TRUE GENERATED TRUE)
    target_sources(${target} PRIVATE "${object}")
    target_compile_definitions(${target} PRIVATE FR_RESOURCE_EMBEDDED)
  else()
    message(FATAL_ERROR "Unknown native resource mode: ${FR_RESOURCE_MODE}")
  endif()
endfunction()
