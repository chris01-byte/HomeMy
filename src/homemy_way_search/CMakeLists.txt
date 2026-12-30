# The slow loops of homemy_navigation/true_shape.py as a small library without ROS.
cmake_minimum_required(VERSION 3.16)
project(homemy_way_search CXX)
find_package(ament_cmake REQUIRED)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
set(CMAKE_CXX_STANDARD 17)
add_library(${PROJECT_NAME} SHARED src/way_search.cpp)
target_compile_options(${PROJECT_NAME} PRIVATE -O3 -Wall -Wextra)
install(TARGETS ${PROJECT_NAME} LIBRARY DESTINATION lib/${PROJECT_NAME})

ament_package()
