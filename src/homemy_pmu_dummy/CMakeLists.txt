# Builds the PMU dummy: the firmware of the PMU with a model of its board, as a program for the robot computer.
# The sources stay where they are tested, in firmware/pmu-esp32.
cmake_minimum_required(VERSION 3.16)
project(homemy_pmu_dummy C)
find_package(ament_cmake REQUIRED)

get_filename_component(HOMEMY_REPOSITORY ${CMAKE_CURRENT_SOURCE_DIR}/../.. REALPATH)
add_subdirectory(${HOMEMY_REPOSITORY}/firmware/pmu-esp32/sim pmu_sim)
install(TARGETS pmu_sim DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})
# The PMU service is no ROS package and runs from the repository: the launch file has to find it.
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/repository "${HOMEMY_REPOSITORY}\n")
install(FILES ${CMAKE_CURRENT_BINARY_DIR}/repository DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(dummy_on_a_robot test/test_dummy_on_a_robot.py TIMEOUT 600)
endif()

ament_package()
